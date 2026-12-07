"""Fetch public Riot Data Dragon names only; never access player data or API keys."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description="Refresh the pinned public TFT name catalog")
    parser.add_argument("--release", default="16.23.1")
    parser.add_argument("--output", type=Path, default=Path("data/catalog/features.json"))
    parser.add_argument("--cache-dir", type=Path, help="Optional directory of previously downloaded public JSON")
    args = parser.parse_args()
    catalog = {
        "schema_version": 1, "provider": "Riot Data Dragon", "release": args.release,
        "assembled_at_utc": datetime.now(timezone.utc).isoformat(),
        "documentation": "https://developer.riotgames.com/docs/tft#data-dragon",
        "sources": [], "traits": {}, "items": {}, "champions": {},
    }
    for locale, language in (("en_US", "en"), ("zh_CN", "zh")):
        for kind, plural in (("trait", "traits"), ("item", "items"), ("champion", "champions")):
            url = f"https://ddragon.leagueoflegends.com/cdn/{args.release}/data/{locale}/tft-{kind}.json"
            cache = args.cache_dir / f"{locale}-{kind}.json" if args.cache_dir else None
            if cache and cache.is_file():
                payload = json.loads(cache.read_text(encoding="utf-8"))
            else:
                request = Request(url, headers={"User-Agent": "TFT-Top4-Explorer/0.1 (SI507 school project)"})
                with urlopen(request, timeout=30) as response:
                    payload = json.load(response)
            entries = payload.get("data")
            if not isinstance(entries, dict) or not entries:
                raise ValueError("Public catalog response has no entries; existing output was not replaced.")
            canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
            catalog["sources"].append({
                "url": url, "locale": locale, "kind": kind, "reported_version": payload.get("version"),
                "canonical_payload_sha256": hashlib.sha256(canonical).hexdigest(),
            })
            for key, entry in entries.items():
                identifier, name = entry.get("id", key), entry.get("name")
                if isinstance(identifier, str) and identifier and isinstance(name, str) and name.strip():
                    catalog[plural].setdefault(identifier, {})[language] = name.strip()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_name(args.output.name + ".tmp")
    temporary.write_text(json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(args.output)
    print(f"Public catalog: {len(catalog['traits'])} traits, {len(catalog['items'])} items, {len(catalog['champions'])} champions.")


if __name__ == "__main__":
    main()
