"""Resumable, bounded breadth-first discovery of real TFT match histories."""

import json
import re
from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path

from .api import RiotAPIError, RiotClient
from .models import DataQualityError
from .scope import AnalysisScope
from .storage import payload_digest, write_json_atomic


class BatchCollector:
    """Collect unique matches, expanding only through accepted match participants.

    Invariants: one status per match ID; failed requests keep their queue position;
    scope cannot change on resume; cached responses cannot silently change. State,
    PUUID frontiers, raw responses, and reports are local and must not be published.
    One collector process at a time may use a state directory.
    """

    def __init__(self, client: RiotClient, scope: AnalysisScope, raw_dir: Path, state_dir: Path):
        if client.platform != scope.platform:
            raise ValueError("Client and analysis scope platforms differ.")
        self.client, self.scope = client, scope
        self.raw_dir, self.state_dir = Path(raw_dir), Path(state_dir)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.state_dir / "state.json"
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
            if self.state.get("schema_version") != 1 or self.state.get("scope") != scope.to_dict():
                raise ValueError("Resume scope/schema differs. Use a different state directory.")
            if self.state.get("raw_directory") != str(self.raw_dir.resolve()):
                raise ValueError("Resume raw directory differs from the original collection.")
        else:
            self.state = {
                "schema_version": 1, "scope": scope.to_dict(),
                "raw_directory": str(self.raw_dir.resolve()),
                "matches": {}, "players": {}, "player_queue": [], "pending_matches": [],
                "seed_initialized": False, "duplicate_history_ids": 0,
                "downloaded_responses": 0, "phase": "ready",
            }
        self.players = deque(self.state["player_queue"])
        self.pending = deque(self.state["pending_matches"])
        self.pending_set = set(self.pending)
        self.calls_used = 0
        self._verify_existing_cache()
        if not self.state["matches"]:
            for path in sorted(self.raw_dir.glob("*.json")):
                if path.name.endswith(".provenance.json"):
                    continue
                if not re.fullmatch(r"[A-Za-z0-9_-]+", path.stem):
                    continue
                payload = json.loads(path.read_text(encoding="utf-8"))
                self._record_payload(path.stem, payload)
        self._checkpoint()

    def _verify_existing_cache(self):
        for match_id, status in self.state["matches"].items():
            if "sha256" not in status:
                continue
            path = self.raw_dir / f"{match_id}.json"
            if not path.is_file():
                raise ValueError("A previously processed cached response is missing; restore it before resuming.")
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload_digest(payload) != status["sha256"]:
                raise ValueError("Cached content changed since collection; refusing to resume with different data.")

    def _add_player(self, puuid):
        if not isinstance(puuid, str) or not puuid or puuid in self.state["players"]:
            return
        if len(self.state["players"]) >= 10000:
            return
        self.state["players"][puuid] = {"offset": 0, "queried": False}
        self.players.append(puuid)

    def _record_payload(self, requested_id: str, payload: dict):
        digest = payload_digest(payload)
        previous = self.state["matches"].get(requested_id)
        if previous:
            if previous.get("sha256") != digest:
                raise ValueError("Conflicting cached responses for one match ID.")
            return
        try:
            self.scope.validate(payload, expected_id=requested_id)
        except DataQualityError as error:
            self.state["matches"][requested_id] = {
                "status": "excluded", "reason": str(error), "sha256": digest,
            }
        else:
            self.state["matches"][requested_id] = {"status": "accepted", "sha256": digest}
            for participant in payload["info"]["participants"]:
                self._add_player(participant.get("puuid"))

    def report(self) -> dict:
        """Return aggregate diagnostics without exposing player or match identifiers."""
        statuses = self.state["matches"].values()
        accepted = sum(item["status"] == "accepted" for item in statuses)
        reasons = Counter(item["reason"] for item in statuses if item["status"] == "excluded")
        return {
            "scope": self.scope.to_dict(), "phase": self.state["phase"],
            "accepted_matches": accepted, "accepted_records": accepted * 8,
            "excluded_matches": sum(reasons.values()), "exclusion_reasons": dict(sorted(reasons.items())),
            "unique_processed_match_ids": len(self.state["matches"]),
            "downloaded_responses": self.state["downloaded_responses"],
            "duplicate_history_ids": self.state["duplicate_history_ids"],
            "discovered_players": len(self.state["players"]),
            "queried_players": sum(p["queried"] for p in self.state["players"].values()),
            "pending_matches": len(self.pending), "queued_players": len(self.players),
            "logical_api_calls_this_run": self.calls_used,
            "http_attempts_this_client": getattr(self.client, "requests_made", None),
            "sampling": "convenience sample from one seed and accepted-match participant histories; not random",
        }

    def _checkpoint(self):
        self.state["player_queue"] = list(self.players)
        self.state["pending_matches"] = list(self.pending)
        self.state["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
        write_json_atomic(self.state_path, self.state)
        write_json_atomic(self.state_dir / "report.json", self.report())

    def _print_progress(self, target: int):
        report = self.report()
        print(
            f"Accepted {report['accepted_matches']}/{target} matches | "
            f"Excluded {report['excluded_matches']} | "
            f"Downloaded {report['downloaded_responses']} | "
            f"API calls this run {self.calls_used}", flush=True,
        )

    def run(
        self, *, target: int, riot_id: str | None = None,
        request_budget: int = 1500, max_players: int = 300,
    ) -> dict:
        """Resume until target, budget, player limit, or frontier exhaustion.

        Each player's history is capped at 100 IDs, in pages of 50. The budget
        counts logical calls; the HTTP client separately counts retry attempts.
        """
        if any(type(x) is not int or x < 1 for x in (target, request_budget, max_players)):
            raise ValueError("Target, request budget, and player limit must be positive integers.")
        self.state["phase"] = "collecting"
        self.calls_used = 0
        self._print_progress(target)
        try:
            while self.report()["accepted_matches"] < target:
                if self.calls_used >= request_budget:
                    self.state["phase"] = "request_budget_reached"
                    break
                if not self.state["seed_initialized"]:
                    if not riot_id:
                        raise ValueError("First collection requires --riot-id; resume can omit it.")
                    self.calls_used += 1
                    seed = self.client.account_puuid(riot_id)
                    self._add_player(seed)
                    if seed in self.players:
                        self.players.remove(seed)
                        self.players.appendleft(seed)
                    self.state["seed_initialized"] = True
                    self._checkpoint()
                    continue
                if self.pending:
                    match_id = self.pending[0]  # Keep pending until processing succeeds.
                    path = self.raw_dir / f"{match_id}.json"
                    if path.is_file():
                        payload = json.loads(path.read_text(encoding="utf-8"))
                    else:
                        self.calls_used += 1
                        try:
                            payload = self.client.match(match_id)
                        except RiotAPIError as error:
                            if error.status_code != 404:
                                raise
                            self.state["matches"][match_id] = {"status": "excluded", "reason": "unavailable_404"}
                            self.pending.popleft()
                            self.pending_set.remove(match_id)
                            self._checkpoint()
                            continue
                        write_json_atomic(path, payload)
                        write_json_atomic(path.with_suffix(".provenance.json"), {
                            "source": "Riot TFT Match API v1", "platform": self.scope.platform,
                            "routing_region": self.client.region, "match_id": match_id,
                            "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
                        })
                        self.state["downloaded_responses"] += 1
                    self._record_payload(match_id, payload)
                    self.pending.popleft()
                    self.pending_set.remove(match_id)
                    self._checkpoint()
                    if len(self.state["matches"]) % 10 == 0:
                        self._print_progress(target)
                    continue
                if not self.players:
                    self.state["phase"] = "frontier_exhausted"
                    break
                puuid = self.players[0]
                player = self.state["players"][puuid]
                if not player["queried"] and self.report()["queried_players"] >= max_players:
                    self.state["phase"] = "player_limit_reached"
                    break
                self.calls_used += 1
                try:
                    ids = self.client.match_ids(
                        puuid, count=50, start=player["offset"],
                        start_time=self.scope.start_time, end_time=self.scope.end_time,
                    )
                except RiotAPIError as error:
                    if error.status_code != 404:
                        raise
                    ids = []
                player["queried"] = True
                player["offset"] += 50
                if len(ids) < 50 or player["offset"] >= 100:
                    self.players.popleft()
                for match_id in ids:
                    if not re.fullmatch(r"[A-Za-z0-9_-]+", match_id):
                        raise ValueError("Unsafe match ID in history response; stopped before file access.")
                    if match_id in self.state["matches"] or match_id in self.pending_set:
                        self.state["duplicate_history_ids"] += 1
                    elif not match_id.startswith(self.scope.platform.upper() + "_"):
                        self.state["matches"][match_id] = {"status": "excluded", "reason": "wrong_platform"}
                    else:
                        self.pending.append(match_id)
                        self.pending_set.add(match_id)
                self._checkpoint()
            else:
                self.state["phase"] = "target_reached"
        except (RiotAPIError, ValueError, OSError, KeyboardInterrupt):
            self.state["phase"] = "interrupted_or_error"
            raise
        finally:
            self._checkpoint()
            self._print_progress(target)
        return self.report()
