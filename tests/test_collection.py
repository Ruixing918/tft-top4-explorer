"""Synthetic API simulations test collection semantics, not game population claims."""

import copy
import json
from collections import Counter

import pytest

from tft_explorer.api import RiotAPIError
from tft_explorer.collection import BatchCollector
from tft_explorer.models import DataQualityError
from tft_explorer.scope import AnalysisScope
from tft_explorer.storage import write_json_atomic


@pytest.fixture
def scoped_match(ranked_match):
    """Test-only payload shaped like an in-scope response, with invented features."""
    payload = copy.deepcopy(ranked_match)
    payload["metadata"]["match_id"] = "NA1_TEST_A"
    payload["info"].update(
        tft_set_number=19, game_datetime=1796342400000, game_version="TEST_RESPONSE_ONLY",
    )
    for index, participant in enumerate(payload["info"]["participants"]):
        participant["puuid"] = f"TEST_PRIVATE_PLAYER_{index}"
    return payload


class FakeClient:
    """Offline stand-in: counts calls and never contacts Riot."""

    platform, region = "na1", "americas"

    def __init__(self, payloads, histories=None):
        self.payloads = payloads
        self.histories = histories if histories is not None else {"TEST_SEED": list(payloads)}
        self.calls = []
        self.requests_made = 0

    def account_puuid(self, riot_id):
        self.calls.append(("account",))
        self.requests_made += 1
        return "TEST_SEED"

    def match_ids(self, puuid, count=50, **kwargs):
        self.calls.append(("history", puuid, kwargs["start"]))
        self.requests_made += 1
        start = kwargs["start"]
        return self.histories.get(puuid, [])[start:start + count]

    def match(self, match_id):
        self.calls.append(("match", match_id))
        self.requests_made += 1
        result = self.payloads[match_id]
        if isinstance(result, Exception):
            raise result
        return copy.deepcopy(result)


def test_scope_uses_match_time_with_inclusive_start_and_exclusive_end(scoped_match):
    scope = AnalysisScope()
    scoped_match["info"]["game_datetime"] = scope.start_time * 1000
    assert len(scope.validate(scoped_match)) == 8
    scoped_match["info"]["game_datetime"] = scope.end_time * 1000 - 1
    assert len(scope.validate(scoped_match)) == 8
    scoped_match["info"]["game_datetime"] += 1
    with pytest.raises(DataQualityError, match="outside_time_window"):
        scope.validate(scoped_match)


@pytest.mark.parametrize("field,value,reason", [
    ("queue_id", 1160, "wrong_mode"), ("tft_set_number", 18, "wrong_set"),
    ("game_datetime", True, "invalid_match_timestamp"),
    ("game_version", "SYNTHETIC_TEST_VERSION", "synthetic_demo"),
])
def test_scope_rejects_contaminating_records(scoped_match, field, value, reason):
    scoped_match["info"][field] = value
    with pytest.raises(DataQualityError, match=reason):
        AnalysisScope().validate(scoped_match)


def test_batch_deduplicates_and_resumes_without_redownloading(tmp_path, scoped_match):
    second = copy.deepcopy(scoped_match)
    second["metadata"]["match_id"] = "NA1_TEST_B"
    client = FakeClient(
        {"NA1_TEST_A": scoped_match, "NA1_TEST_B": second},
        {"TEST_SEED": ["NA1_TEST_A", "NA1_TEST_A", "NA1_TEST_B"]},
    )
    raw, state = tmp_path / "raw", tmp_path / "state"
    collector = BatchCollector(client, AnalysisScope(), raw, state)
    first_report = collector.run(target=2, riot_id="Test#NA1", request_budget=3)
    assert first_report["accepted_matches"] == 1
    assert first_report["phase"] == "request_budget_reached"
    assert first_report["duplicate_history_ids"] == 1

    fresh_client = FakeClient({"NA1_TEST_B": second})
    resumed = BatchCollector(fresh_client, AnalysisScope(), raw, state)
    report = resumed.run(target=2)
    assert report["accepted_records"] == 16
    assert report["phase"] == "target_reached"
    assert fresh_client.calls == [("match", "NA1_TEST_B")]
    assert Counter(call[1] for call in client.calls if call[0] == "match") == {"NA1_TEST_A": 1}


def test_wrong_set_and_missing_match_are_reported_not_added_to_denominator(tmp_path, scoped_match):
    wrong = copy.deepcopy(scoped_match)
    wrong["metadata"]["match_id"] = "NA1_TEST_WRONG"
    wrong["info"]["tft_set_number"] = 18
    client = FakeClient({
        "NA1_TEST_WRONG": wrong,
        "NA1_TEST_404": RiotAPIError("Not found", status_code=404),
        "NA1_TEST_A": scoped_match,
    })
    collector = BatchCollector(client, AnalysisScope(), tmp_path / "raw", tmp_path / "state")
    report = collector.run(target=1, riot_id="Test#NA1")
    assert report["accepted_records"] == 8
    assert report["exclusion_reasons"] == {"unavailable_404": 1, "wrong_set": 1}


def test_auth_failure_preserves_pending_work_for_new_key(tmp_path, scoped_match):
    raw, state = tmp_path / "raw", tmp_path / "state"
    bad = FakeClient({"NA1_TEST_A": RiotAPIError("Forbidden", status_code=403)})
    collector = BatchCollector(bad, AnalysisScope(), raw, state)
    with pytest.raises(RiotAPIError):
        collector.run(target=1, riot_id="Test#NA1")
    checkpoint = json.loads((state / "state.json").read_text())
    assert checkpoint["pending_matches"] == ["NA1_TEST_A"]
    assert checkpoint["matches"] == {}
    good = FakeClient({"NA1_TEST_A": scoped_match})
    assert BatchCollector(good, AnalysisScope(), raw, state).run(target=1)["accepted_matches"] == 1
    assert good.calls == [("match", "NA1_TEST_A")]


def test_resume_refuses_changed_raw_data_or_changed_scope(tmp_path, scoped_match):
    raw, state = tmp_path / "raw", tmp_path / "state"
    client = FakeClient({"NA1_TEST_A": scoped_match})
    BatchCollector(client, AnalysisScope(), raw, state).run(target=1, riot_id="Test#NA1")
    with pytest.raises(ValueError, match="scope/schema"):
        BatchCollector(client, AnalysisScope(set_number=18), raw, state)
    scoped_match["info"]["participants"][0]["units"][0]["itemNames"] = ["CHANGED_TEST_ITEM"]
    write_json_atomic(raw / "NA1_TEST_A.json", scoped_match)
    with pytest.raises(ValueError, match="content changed"):
        BatchCollector(client, AnalysisScope(), raw, state)
