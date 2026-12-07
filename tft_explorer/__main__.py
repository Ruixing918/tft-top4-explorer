"""Collect, inspect, and freeze a bounded real-data cohort for offline analysis."""

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .api import PLATFORM_ROUTES, RiotAPIError, RiotClient
from .config import get_api_key
from .models import DataQualityError, parse_ranked_match
from .scope import AnalysisScope, utc_seconds
from .analysis_cli import ANALYSIS_COMMANDS, register_analysis_commands, run_analysis_command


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
    """Run collection or verified offline inspection, analysis, and evaluation."""
    parser = argparse.ArgumentParser(description="TFT Top-4 Explorer: collection and offline snapshots")
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect", help="Collect a small real sample from one player's history")
    collect.add_argument("--riot-id", required=True, help="Complete Riot ID, e.g. PlayerName#NA1")
    collect.add_argument("--platform", choices=PLATFORM_ROUTES, default="na1")
    collect.add_argument("--count", type=int, default=1, help="Number of recent responses to download (1..20)")
    collect.add_argument("--output", type=Path, default=Path("data/raw"))
    inspect = commands.add_parser("inspect", help="Inspect a raw match JSON without accessing the API")
    inspect.add_argument("file", type=Path)
    batch = commands.add_parser("batch", help="Resume bounded collection from participant histories")
    batch.add_argument("--riot-id", help="Required on first run; not needed after seed is saved")
    batch.add_argument("--platform", choices=PLATFORM_ROUTES, default="na1")
    batch.add_argument("--set-number", type=int, default=19)
    batch.add_argument("--start-utc", default="2026-12-01T00:00:00Z")
    batch.add_argument("--end-utc", default="2026-12-08T00:00:00Z")
    batch.add_argument("--target", type=int, default=1000)
    batch.add_argument("--request-budget", type=int, default=1500)
    batch.add_argument("--max-players", type=int, default=300)
    batch.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    batch.add_argument("--state-dir", type=Path, default=Path("data/local/collection"))
    freeze = commands.add_parser("freeze", help="Freeze accepted records without an API key")
    freeze.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    freeze.add_argument("--state-dir", type=Path, default=Path("data/local/collection"))
    freeze.add_argument("--output", type=Path, default=Path("data/local/snapshot"))
    freeze.add_argument("--archive", type=Path, help="Optional course-private ZIP path, e.g. under output/data/")
    verify = commands.add_parser("verify-data", help="Verify and load a frozen real snapshot offline")
    verify.add_argument("--snapshot", type=Path, default=Path("data/local/snapshot"))
    package = commands.add_parser("package", help="Package an existing verified snapshot for private course use")
    package.add_argument("--snapshot", type=Path, default=Path("data/local/snapshot"))
    package.add_argument("--output", type=Path, required=True)
    register_analysis_commands(commands)
    args = parser.parse_args(argv)
    try:
        if args.command in ANALYSIS_COMMANDS:
            return run_analysis_command(args)
        if args.command == "inspect":
            payload = json.loads(args.file.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("The match file must contain a JSON object.")
            return 0 if inspect_match(payload) else 2
        if args.command == "batch":
            from .collection import BatchCollector

            scope = AnalysisScope(args.platform, args.set_number, utc_seconds(args.start_utc), utc_seconds(args.end_utc))
            client = RiotClient(get_api_key(), args.platform)
            collector = BatchCollector(client, scope, args.raw_dir, args.state_dir)
            print("Scope: " + scope.describe(), flush=True)
            report = collector.run(
                target=args.target, riot_id=args.riot_id, request_budget=args.request_budget,
                max_players=args.max_players,
            )
            print("Collection phase: " + report["phase"], flush=True)
            return 0 if report["phase"] == "target_reached" else 2
        if args.command == "freeze":
            from .snapshot import freeze_snapshot, package_snapshot

            manifest = freeze_snapshot(args.raw_dir, args.state_dir, args.output)
            print(f"Frozen matches: {manifest['match_count']} | Records: {manifest['record_count']}")
            print("Records SHA-256: " + manifest["records_sha256"])
            if args.archive:
                print("Archive SHA-256: " + package_snapshot(args.output, args.archive))
            return 0
        if args.command == "verify-data":
            from .snapshot import load_snapshot

            dataset = load_snapshot(args.snapshot)
            print(f"Verified real snapshot: {dataset.manifest['match_count']} matches | {len(dataset.records)} records")
            print("Top-four records: " + str(sum(record.top_four for record in dataset.records)))
            print("No API key or network request was used.")
            return 0
        if args.command == "package":
            from .snapshot import package_snapshot

            print("Archive SHA-256: " + package_snapshot(args.snapshot, args.output))
            return 0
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
    except (RiotAPIError, ValueError, OSError, KeyError, TypeError) as error:
        print(f"Error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
