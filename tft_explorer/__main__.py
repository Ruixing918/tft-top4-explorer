"""Step-one CLI: download a small sample and inspect its data quality."""

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .api import PLATFORM_ROUTES, RiotAPIError, RiotClient
from .config import get_api_key
from .models import DataQualityError, parse_ranked_match


def inspect_match(payload: dict) -> bool:
    """Print a non-identifying summary and return whether the quality gate passes."""
    metadata = payload.get("metadata", {})
    info = payload.get("info", {})
    if not isinstance(metadata, dict) or not isinstance(info, dict):
        print("  REJECTED for analysis: malformed metadata or info")
        return False
    print(f"Match: {metadata.get('match_id', 'unknown')}")
    print(f"  Queue: {info.get('queue_id', 'unknown')} | Set: {info.get('tft_set_number', 'unknown')}")
    print(f"  Version (reported): {info.get('game_version', 'unknown')}")
    try:
        records = parse_ranked_match(payload)
    except DataQualityError as error:
        print(f"  REJECTED for analysis: {error}")
        return False
    print(f"  Valid player records: {len(records)} | Top-four records: {sum(x.top_four for x in records)}")
    print(f"  Unique active traits: {len(set().union(*(x.active_traits for x in records)))}")
    print(f"  Unique item names: {len(set().union(*(x.items for x in records)))}")
    print("  Placements: " + ", ".join(str(x.placement) for x in sorted(records, key=lambda x: x.placement)))
    return True


def main(argv: list[str] | None = None) -> int:
    """Collect raw responses or inspect an existing local response without a key."""
    parser = argparse.ArgumentParser(description="TFT Top-4 Explorer: first real-data check")
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect", help="Collect a small real sample from one player's history")
    collect.add_argument("--riot-id", required=True, help="Complete Riot ID, e.g. PlayerName#NA1")
    collect.add_argument("--platform", choices=PLATFORM_ROUTES, default="na1")
    collect.add_argument("--count", type=int, default=1, help="Number of recent responses to download (1..20)")
    collect.add_argument("--output", type=Path, default=Path("data/raw"))
    inspect = commands.add_parser("inspect", help="Inspect a raw match JSON without accessing the API")
    inspect.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            payload = json.loads(args.file.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("The match file must contain a JSON object.")
            return 0 if inspect_match(payload) else 2
        if not 1 <= args.count <= 20:
            parser.error("For this initial check, --count must be between 1 and 20.")
        client = RiotClient(get_api_key(), args.platform)
        puuid = client.account_puuid(args.riot_id)
        match_ids = client.match_ids(puuid, args.count)
        if not match_ids:
            raise ValueError("No recent TFT matches found. Try a player with recent games on this platform.")
        args.output.mkdir(parents=True, exist_ok=True)
        valid = 0
        for match_id in match_ids:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", match_id):
                raise ValueError("Unexpected match ID format; stopped before writing a file.")
            destination = args.output / f"{match_id}.json"
            if destination.exists():
                payload = json.loads(destination.read_text(encoding="utf-8"))
                print("Using cached response.")
            else:
                payload = client.match(match_id)
                destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                # A sidecar records collection provenance without credentials or the seed Riot ID.
                provenance = {
                    "source": "Riot TFT Match API v1",
                    "platform": args.platform,
                    "routing_region": client.region,
                    "match_id": match_id,
                    "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
                }
                destination.with_suffix(".provenance.json").write_text(
                    json.dumps(provenance, indent=2), encoding="utf-8"
                )
            if not isinstance(payload, dict):
                raise ValueError("The cached match must be a JSON object.")
            valid += inspect_match(payload)
        print(f"Saved/cached responses: {len(match_ids)} | Analysis-ready matches: {valid}")
        print("Raw responses remain local in data/raw; no ranking has been computed yet.")
        return 0 if valid else 2
    except (RiotAPIError, ValueError, OSError) as error:
        print(f"Error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
