"""Independent full scans: no index, posting sets, or indexed aggregation helpers."""

from fractions import Fraction

from .analysis import CohortComparison, FeatureKey, FeatureResult, PlacementSummary, Query, validate_ranking
from .models import DataQualityError, ParticipantRecord


class ScanEngine:
    """Simple correctness reference for the index, with an O(Nr) query scan."""

    def __init__(self, records):
        self.records = tuple(records)
        seen = set()
        for record in self.records:
            if not isinstance(record, ParticipantRecord):
                raise TypeError("Analysis inputs must be ParticipantRecord objects.")
            key = (record.match_id, record.placement)
            if key in seen:
                raise DataQualityError("Duplicate observation identity in analysis input.")
            seen.add(key)

    @staticmethod
    def _matches(record: ParticipantRecord, query: Query) -> bool:
        for trait in query.traits:
            if trait not in record.active_traits:
                return False
        for item in query.items:
            if item not in record.items:
                return False
        return True

    def select(self, query: Query = Query()) -> frozenset[int]:
        return frozenset(i for i, record in enumerate(self.records) if self._matches(record, query))

    def summary(self, query: Query = Query()) -> PlacementSummary:
        n = top4 = total = 0
        bins = [0] * 8
        for record in self.records:
            if self._matches(record, query):
                n += 1
                top4 += int(record.placement < 5)
                total += record.placement
                bins[record.placement - 1] += 1
        return PlacementSummary(n, top4, total, tuple(bins))

    def detail(self, feature: FeatureKey, within: Query = Query()) -> FeatureResult:
        cohort_size = n = top4 = total = 0
        bins = [0] * 8
        for record in self.records:
            if not self._matches(record, within):
                continue
            cohort_size += 1
            features = record.active_traits if feature.kind == "trait" else record.items
            if feature.identifier in features:
                n += 1
                top4 += int(record.placement <= 4)
                total += record.placement
                bins[record.placement - 1] += 1
        return FeatureResult(feature, PlacementSummary(n, top4, total, tuple(bins)), cohort_size)

    def rank(
        self, kind: str, *, within: Query = Query(), min_samples: int = 30,
        limit: int | None = 20, order_by: str = "top4_rate",
    ) -> tuple[FeatureResult, ...]:
        validate_ranking(kind, min_samples, limit, order_by)
        totals, cohort_size = {}, 0
        for record in self.records:
            if not self._matches(record, within):
                continue
            cohort_size += 1
            for identifier in (record.active_traits if kind == "trait" else record.items):
                counts = totals.setdefault(identifier, {"n": 0, "wins": 0, "sum": 0, "bins": [0] * 8})
                counts["n"] += 1
                counts["wins"] += int(record.placement <= 4)
                counts["sum"] += record.placement
                counts["bins"][record.placement - 1] += 1
        rows = [FeatureResult(
            FeatureKey(kind, name), PlacementSummary(t["n"], t["wins"], t["sum"], tuple(t["bins"])), cohort_size,
        ) for name, t in totals.items() if t["n"] >= min_samples]
        # Keep sorting logic separate from the index implementation as well.
        if order_by == "top4_rate":
            key = lambda row: (-Fraction(row.summary.top4_count, row.summary.sample_count),
                               -row.summary.sample_count, row.feature.identifier)
        elif order_by == "average_placement":
            key = lambda row: (Fraction(row.summary.placement_sum, row.summary.sample_count),
                               -row.summary.sample_count, row.feature.identifier)
        else:
            key = lambda row: (-row.summary.sample_count, row.feature.identifier)
        rows.sort(key=key)
        return tuple(rows if limit is None else rows[:limit])

    def compare(self, feature: FeatureKey, within: Query = Query()) -> CohortComparison:
        bins = [[0] * 8, [0] * 8]
        for record in self.records:
            if self._matches(record, within):
                features = record.active_traits if feature.kind == "trait" else record.items
                group = 0 if feature.identifier in features else 1
                bins[group][record.placement - 1] += 1
        summaries = [PlacementSummary(sum(b), sum(b[:4]), sum((i + 1) * n for i, n in enumerate(b)), tuple(b)) for b in bins]
        return CohortComparison(feature, summaries[0], summaries[1])
