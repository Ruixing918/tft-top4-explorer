"""Mocked requests exercise failure handling without sending any real API calls."""

import io
import json
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from tft_explorer import api
from tft_explorer.api import RiotAPIError, RiotClient


def test_riot_id_is_encoded_and_key_is_a_header_not_a_url(monkeypatch):
    requests = []

    def fake_open(request, timeout):
        requests.append(request)
        return io.BytesIO(b'{"puuid":"TEST_PUUID"}')

    monkeypatch.setattr(api, "urlopen", fake_open)
    assert RiotClient("TEST_KEY", "euw1").account_puuid("Player Name#EUW") == "TEST_PUUID"
    assert requests[0].full_url == (
        "https://europe.api.riotgames.com/riot/account/v1/accounts/by-riot-id/Player%20Name/EUW"
    )
    assert "TEST_KEY" not in requests[0].full_url
    assert requests[0].get_header("X-riot-token") == "TEST_KEY"
    assert requests[0].get_header("User-agent") == "TFT-Top4-Explorer/0.1 (SI507 school project)"


def test_expired_key_stops_without_retry_or_response_body_leak(monkeypatch):
    attempts = []

    def denied(request, timeout):
        attempts.append(request)
        raise HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"PRIVATE_BODY"))

    monkeypatch.setattr(api, "urlopen", denied)
    with pytest.raises(RiotAPIError) as error:
        RiotClient("TEST_KEY").match("NA1_TEST_ONLY")
    assert len(attempts) == 1
    assert "403" in str(error.value)
    assert "TEST_KEY" not in str(error.value)
    assert "PRIVATE_BODY" not in str(error.value)


def test_history_pagination_and_epoch_seconds_are_sent_as_query_parameters(monkeypatch):
    requests = []

    def fake_open(request, timeout):
        requests.append(request)
        return io.BytesIO(b'["NA1_TEST_A", "NA1_TEST_A", "NA1_TEST_B"]')

    monkeypatch.setattr(api, "urlopen", fake_open)
    ids = RiotClient("TEST_KEY").match_ids("TEST_PUUID", count=50, start=50, start_time=100, end_time=200)
    assert ids == ["NA1_TEST_A", "NA1_TEST_B"]
    assert parse_qs(urlsplit(requests[0].full_url).query) == {
        "start": ["50"], "count": ["50"], "startTime": ["100"], "endTime": ["200"],
    }


def test_rate_limit_waits_for_retry_after_then_retries(monkeypatch):
    attempts, waits = [], []

    def sometimes_limited(request, timeout):
        attempts.append(request)
        if len(attempts) == 1:
            raise HTTPError(request.full_url, 429, "Limited", {"Retry-After": "7"}, None)
        return io.BytesIO(b'{"metadata":{}}')

    monkeypatch.setattr(api, "urlopen", sometimes_limited)
    monkeypatch.setattr(api.time, "sleep", waits.append)
    assert RiotClient("TEST_KEY").match("NA1_TEST_ONLY") == {"metadata": {}}
    assert len(attempts) == 2
    assert 7.0 in waits


def test_persistent_rate_limit_has_a_bounded_number_of_retries(monkeypatch):
    attempts = []

    def always_limited(request, timeout):
        attempts.append(request)
        raise HTTPError(request.full_url, 429, "Limited", {"Retry-After": "1"}, None)

    monkeypatch.setattr(api, "urlopen", always_limited)
    monkeypatch.setattr(api.time, "sleep", lambda seconds: None)
    with pytest.raises(RiotAPIError, match="two retries"):
        RiotClient("TEST_KEY").match("NA1_TEST_ONLY")
    assert len(attempts) == 3


def test_collect_and_reinspect_cache_without_a_key(monkeypatch, tmp_path, capsys, ranked_match):
    from tft_explorer.__main__ import main

    calls = []

    def fake_open(request, timeout):
        calls.append(request.full_url)
        if "/accounts/by-riot-id/" in request.full_url:
            payload = {"puuid": "TEST_PUUID"}
        elif "/by-puuid/" in request.full_url:
            payload = ["NA1_TEST_ONLY", "NA1_TEST_ONLY"]
        else:
            payload = ranked_match
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setenv("RIOT_API_KEY", "TEST_KEY")
    monkeypatch.setattr(api, "urlopen", fake_open)
    monkeypatch.setattr(api.time, "sleep", lambda seconds: None)
    output = tmp_path / "raw"
    args = ["collect", "--riot-id", "Test#NA1", "--count", "2", "--output", str(output)]
    assert main(args) == 0
    assert len(calls) == 3
    saved = output / "NA1_TEST_ONLY.json"
    assert json.loads(saved.read_text()) == ranked_match
    provenance_text = saved.with_suffix(".provenance.json").read_text()
    assert json.loads(provenance_text)["source"] == "Riot TFT Match API v1"
    assert "TEST_KEY" not in provenance_text
    assert "TEST_KEY" not in capsys.readouterr().out

    assert main(args) == 0
    assert len(calls) == 5  # account + history; no second match-detail download
    monkeypatch.delenv("RIOT_API_KEY")
    assert main(["inspect", str(saved)]) == 0
    assert len(calls) == 5  # offline inspection sends no requests
