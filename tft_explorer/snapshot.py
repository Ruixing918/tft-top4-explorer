"""Freeze and verify normalized real-data snapshots without online dependencies."""

import hashlib
import json
import platform
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .models import DataQualityError, ParticipantRecord
from .scope import AnalysisScope
from .storage import canonical_bytes, payload_digest, write_bytes_atomic, write_json_atomic


@dataclass(frozen=True)
class FrozenDataset:
    """Verified records and their provenance manifest for offline analysis.

    Invariants enforced by load_snapshot: hash verified, fixed scope, one unique
    board per match/placement, eight ranks per match, and declared counts agree.
    """

    records: tuple[ParticipantRecord, ...]
    manifest: dict


def feature_totals(records) -> dict:
    """Integer reference totals; per-board sets prevent repeated-item weighting."""
    result = {"traits": {}, "items": {}}
    for record in records:
        for dimension, features in (("traits", record.active_traits), ("items", record.items)):
            for feature in sorted(features):
                counts = result[dimension].setdefault(
                    feature, {"sample_count": 0, "top4_count": 0, "placement_sum": 0},
                )
                counts["sample_count"] += 1
                counts["top4_count"] += int(record.top_four)
                counts["placement_sum"] += record.placement
    return result


def freeze_snapshot(raw_dir: Path, state_dir: Path, output_dir: Path) -> dict:
    """Freeze exactly the accepted collection catalog; never synthesize missing data."""
    raw_dir, state_dir, output_dir = map(Path, (raw_dir, state_dir, output_dir))
    state = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    if state.get("schema_version") != 1:
        raise ValueError("Unsupported collection-state schema.")
    if state.get("raw_directory") != str(raw_dir.resolve()):
        raise ValueError("Collection state refers to a different raw directory.")
    scope = AnalysisScope(**state["scope"])
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("Snapshot output must be new or empty; frozen data is not overwritten.")
    rows, observations, sources, excluded = [], [], {}, defaultdict(int)
    for match_id, status in sorted(state["matches"].items()):
        if status["status"] != "accepted":
            excluded[status["reason"]] += 1
            continue
        path = raw_dir / f"{match_id}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload_digest(payload) != status["sha256"]:
            raise ValueError("Accepted cached content changed; refusing to freeze it.")
        records = scope.validate(payload, expected_id=match_id)
        info = payload["info"]
        for record in sorted(records, key=lambda item: item.placement):
            observations.append(record)
            rows.append({
                "record_id": f"{record.match_id}:{record.placement}",
                "match_id": record.match_id, "placement": record.placement,
                "active_traits": sorted(record.active_traits), "items": sorted(record.items),
                "game_datetime": info["game_datetime"],
                "queue_id": info["queue_id"], "set_number": info["tft_set_number"],
                "reported_version": info.get("game_version", ""),
            })
        provenance = path.with_suffix(".provenance.json")
        fetched_at = None
        if provenance.is_file():
            fetched_at = json.loads(provenance.read_text(encoding="utf-8")).get("fetched_at_utc")
        sources[match_id] = {"canonical_raw_sha256": status["sha256"], "fetched_at_utc": fetched_at}
    if not rows:
        raise ValueError("No accepted real records to freeze. Synthetic demos are never substituted.")
    encoded = b"".join(canonical_bytes(row) for row in rows)
    manifest = {
        "schema_version": 1, "data_kind": "real_api_snapshot", "scope": scope.to_dict(),
        "normalization": "per_board_feature_presence_v1", "python_version": platform.python_version(),
        "source": "Riot TFT Match API v1", "source_matches": sources,
        "sampling": "one seed and accepted-match participant histories; convenience sample, not random",
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "records_file": "records.jsonl", "records_sha256": hashlib.sha256(encoded).hexdigest(),
        "match_count": len(sources), "record_count": len(rows),
        "top4_count": sum(row["placement"] <= 4 for row in rows),
        "expected_feature_totals": feature_totals(observations),
        "excluded_match_counts": dict(sorted(excluded.items())),
        "cleaning": {
            "trait_presence": "tier_current > 0; combine active tiers under one source ID",
            "item_presence": "unique itemNames across one final board; all reported equipped types",
            "quality_gate": "complete standard-ranked boards, eight placements 1..8 exactly once",
            "identifiers": "account identifiers omitted; match ID retained for row identity and provenance",
            "patch": "reported value retained; unknown placeholders are not inferred from dates",
            "discovery": "breadth-first through accepted participants; at most 100 history IDs per player and 10000 discovered players",
        },
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    write_bytes_atomic(output_dir / "records.jsonl", encoded)
    write_json_atomic(output_dir / "manifest.json", manifest)
    load_snapshot(output_dir)
    return manifest


def load_snapshot(directory: Path) -> FrozenDataset:
    """Verify hashes, scope, identities and counts, then load without any API calls."""
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if (not isinstance(manifest, dict) or manifest.get("schema_version") != 1
            or manifest.get("data_kind") != "real_api_snapshot"
            or manifest.get("normalization") != "per_board_feature_presence_v1"):
        raise DataQualityError("Unsupported or non-analysis snapshot schema.")
    if manifest.get("records_file") != "records.jsonl":
        raise DataQualityError("Unexpected records filename.")
    encoded = (directory / "records.jsonl").read_bytes()
    if hashlib.sha256(encoded).hexdigest() != manifest.get("records_sha256"):
        raise DataQualityError("Snapshot SHA-256 mismatch; the records file changed or is incomplete.")
    scope = AnalysisScope(**manifest["scope"])
    records, seen, groups, match_metadata = [], set(), defaultdict(list), {}
    for line in encoded.decode("utf-8").splitlines():
        row = json.loads(line)
        if not isinstance(row, dict):
            raise DataQualityError("Invalid snapshot record.")
        for field in ("active_traits", "items"):
            values = row.get(field)
            if (not isinstance(values, list) or any(not isinstance(x, str) or not x.strip() for x in values)
                    or len(set(values)) != len(values)):
                raise DataQualityError("Snapshot feature lists must contain unique, nonempty string IDs.")
        record = ParticipantRecord(
            row.get("match_id"), row.get("placement"),
            frozenset(row["active_traits"]), frozenset(row["items"]),
        )
        if not record.match_id.startswith(scope.platform.upper() + "_"):
            raise DataQualityError("Snapshot contains a different platform.")
        if row.get("queue_id") != 1100 or row.get("set_number") != scope.set_number:
            raise DataQualityError("Snapshot mode or set differs from its manifest scope.")
        expected_id = f"{record.match_id}:{record.placement}"
        if row.get("record_id") != expected_id or expected_id in seen:
            raise DataQualityError("Invalid or duplicate snapshot observation ID.")
        timestamp = row.get("game_datetime")
        if type(timestamp) is not int or not scope.start_time * 1000 <= timestamp < scope.end_time * 1000:
            raise DataQualityError("Snapshot record is outside its declared time scope.")
        meta = (timestamp, row.get("reported_version"))
        if record.match_id in match_metadata and match_metadata[record.match_id] != meta:
            raise DataQualityError("Inconsistent metadata within one snapshot match.")
        match_metadata[record.match_id] = meta
        seen.add(expected_id)
        groups[record.match_id].append(record.placement)
        records.append(record)
    if not records or any(sorted(ranks) != list(range(1, 9)) for ranks in groups.values()):
        raise DataQualityError("Snapshot must contain complete, unique eight-player matches.")
    if set(groups) != set(manifest.get("source_matches", {})):
        raise DataQualityError("Snapshot provenance does not match its observation identities.")
    expected = (len(groups), len(records), sum(record.top_four for record in records))
    declared = tuple(manifest.get(field) for field in ("match_count", "record_count", "top4_count"))
    if declared != expected:
        raise DataQualityError("Snapshot counts disagree with the verified records.")
    if feature_totals(records) != manifest.get("expected_feature_totals"):
        raise DataQualityError("Snapshot feature totals disagree with the frozen reference totals.")
    return FrozenDataset(tuple(records), manifest)


def package_snapshot(directory: Path, archive: Path) -> str:
    """Create a course-private ZIP, after verification; return its SHA-256 checksum."""
    directory, archive = Path(directory), Path(archive)
    load_snapshot(directory)
    unit_files = [directory / name for name in ('unit_manifest.json', 'units.jsonl')]
    if any(path.exists() for path in unit_files):
        from .unit_snapshot import load_units
        load_units(directory)
    if archive.exists():
        raise ValueError("Snapshot archive already exists; use a new filename.")
    archive.parent.mkdir(parents=True, exist_ok=True)
    temporary = archive.with_name(archive.name + ".tmp")
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        names = ['manifest.json', 'records.jsonl'] + ([path.name for path in unit_files] if all(path.exists() for path in unit_files) else [])
        for name in names:
            bundle.write(directory / name, arcname=name)
    temporary.replace(archive)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    write_bytes_atomic(archive.with_suffix(archive.suffix + ".sha256"), f"{digest}  {archive.name}\n".encode())
    return digest
