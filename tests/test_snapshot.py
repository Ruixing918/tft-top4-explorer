"""Use invented payloads to verify freezing, integrity checks, and offline loading."""

import hashlib
import json
import zipfile

import pytest

from tft_explorer import api
from tft_explorer.collection import BatchCollector
from tft_explorer.models import DataQualityError
from tft_explorer.scope import AnalysisScope
from tft_explorer.snapshot import freeze_snapshot, load_snapshot, package_snapshot
from tft_explorer.storage import canonical_bytes, write_json_atomic
from test_collection import FakeClient, scoped_match  # shared test-only fixture


@pytest.fixture
def snapshot_case(tmp_path, scoped_match):
    raw, state, snapshot = (tmp_path / name for name in ("raw", "state", "snapshot"))
    client = FakeClient({"NA1_TEST_A": scoped_match})
    BatchCollector(client, AnalysisScope(), raw, state).run(target=1, riot_id="Test#NA1")
    freeze_snapshot(raw, state, snapshot)
    return raw, state, snapshot


def test_snapshot_load_is_offline_and_contains_no_account_identifiers(snapshot_case, monkeypatch):
    raw, state, snapshot = snapshot_case
    monkeypatch.delenv("RIOT_API_KEY", raising=False)
    monkeypatch.setattr(api, "urlopen", lambda *a, **k: pytest.fail("Offline loader made a request"))
    dataset = load_snapshot(snapshot)
    assert len(dataset.records) == 8
    assert sum(record.top_four for record in dataset.records) == 4
    assert dataset.records[0].items == frozenset({"TEST_Item"})
    assert dataset.manifest["expected_feature_totals"]["items"]["TEST_Item"] == {
        "sample_count": 8, "top4_count": 4, "placement_sum": 36,
    }
    text = (snapshot / "records.jsonl").read_text()
    assert '"puuid"' not in text and "TEST_PRIVATE_PLAYER" not in text and "RIOT_API_KEY" not in text


def test_changed_or_truncated_snapshot_fails_checksum(snapshot_case):
    snapshot = snapshot_case[2]
    path = snapshot / "records.jsonl"
    path.write_bytes(path.read_bytes()[:-10])
    with pytest.raises(DataQualityError, match="SHA-256"):
        load_snapshot(snapshot)


def test_duplicate_rows_are_rejected_even_with_recomputed_checksum(snapshot_case):
    snapshot = snapshot_case[2]
    path = snapshot / "records.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[7] = rows[0]
    encoded = b"".join(canonical_bytes(row) for row in rows)
    path.write_bytes(encoded)
    manifest = json.loads((snapshot / "manifest.json").read_text())
    manifest["records_sha256"] = hashlib.sha256(encoded).hexdigest()
    write_json_atomic(snapshot / "manifest.json", manifest)
    with pytest.raises(DataQualityError, match="duplicate"):
        load_snapshot(snapshot)


def test_manifest_cannot_claim_different_sample_counts(snapshot_case):
    snapshot = snapshot_case[2]
    manifest = json.loads((snapshot / "manifest.json").read_text())
    manifest["record_count"] = 80
    write_json_atomic(snapshot / "manifest.json", manifest)
    with pytest.raises(DataQualityError, match="counts disagree"):
        load_snapshot(snapshot)


def test_manifest_cannot_relabel_the_frozen_set(snapshot_case):
    snapshot = snapshot_case[2]
    manifest = json.loads((snapshot / "manifest.json").read_text())
    manifest["scope"]["set_number"] = 18
    write_json_atomic(snapshot / "manifest.json", manifest)
    with pytest.raises(DataQualityError, match="mode or set"):
        load_snapshot(snapshot)


def test_feature_reference_totals_are_checked_not_only_overall_record_count(snapshot_case):
    snapshot = snapshot_case[2]
    manifest = json.loads((snapshot / "manifest.json").read_text())
    manifest["expected_feature_totals"]["items"]["TEST_Item"]["sample_count"] = 24
    write_json_atomic(snapshot / "manifest.json", manifest)
    with pytest.raises(DataQualityError, match="feature totals"):
        load_snapshot(snapshot)


def test_freeze_refuses_source_changes_and_existing_output(snapshot_case):
    raw, state, snapshot = snapshot_case
    with pytest.raises(ValueError, match="not overwritten"):
        freeze_snapshot(raw, state, snapshot)
    payload = json.loads((raw / "NA1_TEST_A.json").read_text())
    payload["info"]["game_version"] = "CHANGED_TEST_VERSION"
    write_json_atomic(raw / "NA1_TEST_A.json", payload)
    with pytest.raises(ValueError, match="content changed"):
        freeze_snapshot(raw, state, snapshot.parent / "new_snapshot")


def test_private_package_contains_only_manifest_and_normalized_records(snapshot_case, tmp_path):
    snapshot = snapshot_case[2]
    archive = tmp_path / "private_snapshot.zip"
    digest = package_snapshot(snapshot, archive)
    assert digest == hashlib.sha256(archive.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive) as bundle:
        assert sorted(bundle.namelist()) == ["manifest.json", "records.jsonl"]
    assert archive.with_suffix(".zip.sha256").is_file()
