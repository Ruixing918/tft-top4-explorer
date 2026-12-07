"""Exact per-board statistics and dictionary/set indexes for repeated queries."""

from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType

from .models import DataQualityError, ParticipantRecord


KINDS = ("trait", "item")
SORT_ORDERS = ("top4_rate", "average_placement", "presence_rate", "sample_count")


@dataclass(frozen=True, order=True)
class FeatureKey:
    """A namespaced source ID; a trait and item with the same text are different."""

    kind: str
    identifier: str

    def __post_init__(self):
        if self.kind not in KINDS or not isinstance(self.identifier, str) or not self.identifier.strip():
            raise ValueError("Feature requires kind 'trait'/'item' and a nonempty source ID.")


@dataclass(frozen=True)
class Query:
    """AND filters on one final board; duplicate predicates have no extra weight."""

    traits: tuple[str, ...] = ()
    items: tuple[str, ...] = ()

    def __post_init__(self):
        for attribute, kind in (("traits", "trait"), ("items", "item")):
            values = getattr(self, attribute)
            if isinstance(values, str):
                raise ValueError("Query filters must be a sequence of IDs, not one string.")
            values = tuple(values)
            for value in values:
                FeatureKey(kind, value)
            object.__setattr__(self, attribute, tuple(sorted(set(values))))

    @property
    def keys(self) -> tuple[FeatureKey, ...]:
        return tuple(FeatureKey("trait", x) for x in self.traits) + tuple(FeatureKey("item", x) for x in self.items)


@dataclass(frozen=True)
class PlacementSummary:
    """Integer sufficient statistics; zero-denominator means/rates are unavailable.

    Invariants: exactly eight histogram bins; counts, top-four counts, and placement
    sum agree with that histogram. Percentages are calculated only at presentation.
    """

    sample_count: int
    top4_count: int
    placement_sum: int
    distribution: tuple[int, ...]

    def __post_init__(self):
        if (not isinstance(self.distribution, tuple) or len(self.distribution) != 8
                or any(type(n) is not int or n < 0 for n in self.distribution)):
            raise ValueError("Placement histogram needs eight nonnegative integer bins.")
        values = (self.sample_count, self.top4_count, self.placement_sum)
        expected = (sum(self.distribution), sum(self.distribution[:4]),
                    sum((i + 1) * n for i, n in enumerate(self.distribution)))
        if any(type(n) is not int for n in values) or values != expected:
            raise ValueError("Summary counts disagree with the placement histogram.")

    @property
    def top4_rate(self) -> float | None:
        return self.top4_count / self.sample_count if self.sample_count else None

    @property
    def average_placement(self) -> float | None:
        return self.placement_sum / self.sample_count if self.sample_count else None

    def to_dict(self) -> dict:
        return {
            "sample_count": self.sample_count, "top4_count": self.top4_count,
            "top4_rate": self.top4_rate, "average_placement": self.average_placement,
            "placement_sum": self.placement_sum, "placement_distribution": list(self.distribution),
        }


@dataclass(frozen=True)
class FeatureResult:
    """Feature statistics within an explicit cohort; presence uses cohort size."""

    feature: FeatureKey
    summary: PlacementSummary
    cohort_size: int

    def __post_init__(self):
        if type(self.cohort_size) is not int or self.cohort_size < self.summary.sample_count:
            raise ValueError("Cohort size cannot be smaller than the feature sample.")

    @property
    def presence_rate(self) -> float | None:
        return self.summary.sample_count / self.cohort_size if self.cohort_size else None

    def to_dict(self) -> dict:
        return {
            "kind": self.feature.kind, "identifier": self.feature.identifier,
            **self.summary.to_dict(), "cohort_size": self.cohort_size,
            "presence_rate": self.presence_rate,
        }


@dataclass(frozen=True)
class CohortComparison:
    """Present versus absent within the same base cohort; this is not causal."""

    feature: FeatureKey
    present: PlacementSummary
    absent: PlacementSummary

    @property
    def rate_difference(self) -> float | None:
        if not self.present.sample_count or not self.absent.sample_count:
            return None
        return self.present.top4_rate - self.absent.top4_rate

    def to_dict(self) -> dict:
        return {
            "kind": self.feature.kind, "identifier": self.feature.identifier,
            "base_cohort_size": self.present.sample_count + self.absent.sample_count,
            "present": self.present.to_dict(), "absent": self.absent.to_dict(),
            "top4_rate_difference": self.rate_difference,
            "interpretation": "descriptive association; not a causal equipment/trait effect",
        }


def validate_ranking(kind: str, min_samples: int, limit: int | None, order_by: str):
    if kind not in KINDS or order_by not in SORT_ORDERS:
        raise ValueError("Unknown feature kind or ranking order.")
    if type(min_samples) is not int or min_samples < 1:
        raise ValueError("Minimum sample size must be a positive integer.")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("Ranking limit must be a positive integer or None.")


def ranking_key(row: FeatureResult, order_by: str):
    """Compare unrounded rational values; then sample descending and ID ascending."""
    summary = row.summary
    if order_by == "top4_rate":
        primary = -Fraction(summary.top4_count, summary.sample_count)
    elif order_by == "average_placement":
        primary = Fraction(summary.placement_sum, summary.sample_count)
    else:  # Within a single cohort, presence and sample count have identical order.
        primary = -summary.sample_count
    return primary, -summary.sample_count, row.feature.identifier


class InvertedIndex:
    """Immutable feature postings over validated observation positions.

    Invariants: identities (match_id, placement) are unique; postings are read-only;
    query intersections never mutate stored sets. Construction costs O(N + F).
    """

    def __init__(self, records):
        self.records = tuple(records)
        seen, postings = set(), {}
        for position, record in enumerate(self.records):
            if not isinstance(record, ParticipantRecord):
                raise TypeError("Analysis inputs must be ParticipantRecord objects.")
            identity = (record.match_id, record.placement)
            if identity in seen:
                raise DataQualityError("Duplicate observation identity in analysis input.")
            seen.add(identity)
            for kind, features in (("trait", record.active_traits), ("item", record.items)):
                for identifier in features:
                    postings.setdefault(FeatureKey(kind, identifier), set()).add(position)
        self.postings = MappingProxyType({key: frozenset(ids) for key, ids in postings.items()})
        self.all_ids = frozenset(range(len(self.records)))

    def select(self, query: Query = Query()) -> frozenset[int]:
        """Return all predicates' intersection, starting with the smallest posting."""
        if not query.keys:
            return self.all_ids
        sets = []
        for key in query.keys:
            posting = self.postings.get(key)
            if not posting:
                return frozenset()
            sets.append(posting)
        sets.sort(key=len)
        if len(sets) == 1:
            return sets[0]
        selected = set(sets[0])
        for posting in sets[1:]:
            selected.intersection_update(posting)
            if not selected:
                break
        return frozenset(selected)


class AnalysisEngine:
    """Index-backed exploration; all statistics are computed from selected boards."""

    def __init__(self, records):
        self.index = InvertedIndex(records)
        self.records = self.index.records

    def select(self, query: Query = Query()) -> frozenset[int]:
        return self.index.select(query)

    def _summarize_ids(self, ids) -> PlacementSummary:
        bins = [0] * 8
        for position in ids:
            bins[self.records[position].placement - 1] += 1
        return PlacementSummary(sum(bins), sum(bins[:4]), sum((i + 1) * n for i, n in enumerate(bins)), tuple(bins))

    def summary(self, query: Query = Query()) -> PlacementSummary:
        return self._summarize_ids(self.select(query))

    def detail(self, feature: FeatureKey, within: Query = Query()) -> FeatureResult:
        cohort = self.select(within)
        ids = cohort.intersection(self.index.postings.get(feature, frozenset()))
        return FeatureResult(feature, self._summarize_ids(ids), len(cohort))

    def search(self, kind: str, text: str = "") -> tuple[FeatureKey, ...]:
        if kind not in KINDS:
            raise ValueError("Unknown feature kind.")
        needle = text.casefold()
        return tuple(sorted(key for key in self.index.postings if key.kind == kind and needle in key.identifier.casefold()))

    def rank(
        self, kind: str, *, within: Query = Query(), min_samples: int = 30,
        limit: int | None = 20, order_by: str = "top4_rate",
    ) -> tuple[FeatureResult, ...]:
        validate_ranking(kind, min_samples, limit, order_by)
        cohort = self.select(within)
        histograms = {}
        for position in cohort:
            record = self.records[position]
            features = record.active_traits if kind == "trait" else record.items
            for identifier in features:
                bins = histograms.setdefault(identifier, [0] * 8)
                bins[record.placement - 1] += 1
        rows = []
        for identifier, bins in histograms.items():
            if sum(bins) < min_samples:
                continue
            summary = PlacementSummary(sum(bins), sum(bins[:4]), sum((i + 1) * n for i, n in enumerate(bins)), tuple(bins))
            rows.append(FeatureResult(FeatureKey(kind, identifier), summary, len(cohort)))
        rows.sort(key=lambda row: ranking_key(row, order_by))
        return tuple(rows if limit is None else rows[:limit])

    def compare(self, feature: FeatureKey, within: Query = Query()) -> CohortComparison:
        cohort = self.select(within)
        present = cohort.intersection(self.index.postings.get(feature, frozenset()))
        return CohortComparison(feature, self._summarize_ids(present), self._summarize_ids(cohort.difference(present)))
