"""Explicit cohort boundaries, independent of API-side filtering behavior."""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from .models import DataQualityError, ParticipantRecord, parse_ranked_match


def utc_seconds(value: str) -> int:
    """Parse a timezone-aware ISO timestamp into whole epoch seconds."""
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.microsecond:
        raise ValueError("Use an ISO timestamp with a timezone and whole seconds.")
    return int(parsed.timestamp())


@dataclass(frozen=True)
class AnalysisScope:
    """A fixed server, set, mode, and half-open match-time interval.

    Invariants: NA/EUW only; positive set; end is strictly after start; all
    timestamps are epoch seconds and apply to match time, never fetch time.
    """

    platform: str = "na1"
    set_number: int = 19
    start_time: int = utc_seconds("2026-12-01T00:00:00Z")
    end_time: int = utc_seconds("2026-12-08T00:00:00Z")

    def __post_init__(self):
        if self.platform not in ("na1", "euw1"):
            raise ValueError("Supported scope platforms are na1 and euw1.")
        if type(self.set_number) is not int or self.set_number < 1:
            raise ValueError("Set number must be a positive integer.")
        if any(type(v) is not int for v in (self.start_time, self.end_time)):
            raise ValueError("Scope timestamps must be integers.")
        if self.start_time >= self.end_time:
            raise ValueError("Scope end must follow scope start.")

    def to_dict(self) -> dict:
        """Canonical configuration used to prevent incompatible resumes."""
        return asdict(self)

    def validate(self, payload: dict, expected_id: str | None = None) -> list[ParticipantRecord]:
        """Apply authoritative local filters, then validate all eight final boards."""
        if not isinstance(payload, dict):
            raise DataQualityError("invalid_payload")
        metadata, info = payload.get("metadata"), payload.get("info")
        if not isinstance(metadata, dict) or not isinstance(info, dict):
            raise DataQualityError("missing_metadata_or_info")
        match_id = metadata.get("match_id")
        if not isinstance(match_id, str) or not match_id.startswith(self.platform.upper() + "_"):
            raise DataQualityError("wrong_platform")
        if expected_id is not None and match_id != expected_id:
            raise DataQualityError("match_id_mismatch")
        if info.get("queue_id") != 1100:
            raise DataQualityError("wrong_mode")
        if info.get("tft_set_number") != self.set_number:
            raise DataQualityError("wrong_set")
        timestamp = info.get("game_datetime")
        if type(timestamp) is not int:
            raise DataQualityError("invalid_match_timestamp")
        if not self.start_time * 1000 <= timestamp < self.end_time * 1000:
            raise DataQualityError("outside_time_window")
        if "SYNTHETIC" in str(info.get("game_version", "")).upper():
            raise DataQualityError("synthetic_demo_is_not_analysis_data")
        return parse_ranked_match(payload)

    def describe(self) -> str:
        """Human-readable scope without any player identifiers."""
        stamp = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat()
        return f"{self.platform}, set {self.set_number}, [{stamp(self.start_time)}, {stamp(self.end_time)})"
