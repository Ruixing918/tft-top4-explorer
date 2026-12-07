"""Discriminating scan/index checks and reproducible real-data query benchmarks."""

import hashlib
import math
import platform
import statistics
import time
import tracemalloc
from collections import Counter

from .analysis import AnalysisEngine, FeatureKey, Query, SORT_ORDERS
from .baseline import ScanEngine
from .storage import canonical_bytes


class AnalysisMismatchError(ValueError):
    """The index violates the independent scan or the frozen integer references."""


def _require(condition: bool, message: str):
    if not condition:
        raise AnalysisMismatchError(message)


def _feature_query(key: FeatureKey) -> Query:
    return Query(traits=(key.identifier,)) if key.kind == "trait" else Query(items=(key.identifier,))


def query_suite(records, single_limit: int | None = None, combination_limit: int = 32) -> tuple[Query, ...]:
    """Deterministic rare-to-common singles, real co-occurrences, unknown, and all.

    The same suite can be reused across input sizes. Query construction and
    correctness checks are outside benchmark timing; results are never cached.
    """
    frequencies = Counter()
    for record in records:
        frequencies.update(FeatureKey("trait", x) for x in record.active_traits)
        frequencies.update(FeatureKey("item", x) for x in record.items)
    keys = sorted(frequencies, key=lambda key: (frequencies[key], key))
    if single_limit is not None and len(keys) > single_limit:
        keys = [keys[i * (len(keys) - 1) // (single_limit - 1)] for i in range(single_limit)]
    missing = "__UNKNOWN_ANALYSIS_FEATURE__"
    while any(key.identifier == missing for key in frequencies):
        missing += "_"
    queries = [Query(), Query(traits=(missing,))] + [_feature_query(key) for key in keys]
    pairs, multi_traits = {}, {}
    step = max(1, len(records) // max(1, combination_limit * 4))
    for record in records[::step]:
        traits, items = sorted(record.active_traits), sorted(record.items)
        if traits and items and len(pairs) < combination_limit:
            pairs[Query(traits=(traits[0],), items=(items[0],))] = None
        if len(traits) > 1 and len(multi_traits) < combination_limit:
            multi_traits[Query(traits=tuple(traits[:2]))] = None
    queries.extend(pairs)
    queries.extend(multi_traits)
    return tuple(dict.fromkeys(queries))


def verify_analysis(dataset) -> dict:
    """Check actual observations, histograms, all features, ranks, and comparisons."""
    indexed, scan = AnalysisEngine(dataset.records), ScanEngine(dataset.records)
    queries = query_suite(dataset.records)
    for query in queries:
        _require(indexed.select(query) == scan.select(query), "Index and scan selected different observation IDs.")
        _require(indexed.summary(query) == scan.summary(query), "Index and scan disagree on query statistics.")
    feature_checks = 0
    for dimension, kind in (("traits", "trait"), ("items", "item")):
        for identifier, expected in dataset.manifest["expected_feature_totals"][dimension].items():
            feature = FeatureKey(kind, identifier)
            detail = indexed.detail(feature)
            _require(detail == scan.detail(feature), "Index and scan disagree on feature details.")
            actual = detail.summary
            _require(
                (actual.sample_count, actual.top4_count, actual.placement_sum)
                == (expected["sample_count"], expected["top4_count"], expected["placement_sum"]),
                "Feature statistics differ from the frozen snapshot references.",
            )
            feature_checks += 1
    # Include all, empty, one real feature, and one multi-predicate cohort.
    contexts = tuple(dict.fromkeys([Query(), queries[1], *queries[2:3], *[q for q in queries if len(q.keys) > 1][:1]]))
    rank_checks = comparison_checks = 0
    features = sorted(indexed.index.postings)
    for context in contexts:
        for kind in ("trait", "item"):
            for minimum in (1, 30):
                for order in SORT_ORDERS:
                    options = dict(within=context, min_samples=minimum, limit=None, order_by=order)
                    _require(indexed.rank(kind, **options) == scan.rank(kind, **options), "Index and scan ranking order differs.")
                    rank_checks += 1
        # Cover both namespaces and every feature, including uncommon equipment.
        for feature in features:
            _require(indexed.compare(feature, context) == scan.compare(feature, context), "Index and scan comparison differs.")
            comparison_checks += 1
    ranking_payload = {
        kind: [row.to_dict() for row in indexed.rank(kind, limit=None)] for kind in ("trait", "item")
    }
    return {
        "status": "passed", "records_sha256": dataset.manifest["records_sha256"],
        "record_count": len(dataset.records), "query_checks": len(queries),
        "feature_detail_checks": feature_checks, "ranking_checks": rank_checks,
        "comparison_checks": comparison_checks,
        "default_rankings_sha256": hashlib.sha256(canonical_bytes(ranking_payload)).hexdigest(),
        "limits": "finite query suite, not exhaustive over every possible combination; hand-calculated tests are also required",
    }


def benchmark(records, *, sizes=None, repeats: int = 5) -> dict:
    """Compare warm queries, with construction separated and correctness checked."""
    records = tuple(records)
    if not records or type(repeats) is not int or repeats < 1:
        raise ValueError("Benchmark needs records and a positive repeat count.")
    if sizes is None:
        sizes = sorted({max(1, len(records) // 4), max(1, len(records) // 2), len(records)})
    if any(type(n) is not int or not 1 <= n <= len(records) for n in sizes):
        raise ValueError("Benchmark sizes must be positive and no larger than the snapshot.")
    queries = query_suite(records, single_limit=32, combination_limit=16)
    results = []
    for size in sorted(set(sizes)):
        subset = records[:size]
        index_builds, scan_builds = [], []
        for _ in range(repeats):
            started = time.perf_counter()
            built_index = AnalysisEngine(subset)
            index_builds.append((time.perf_counter() - started) * 1000)
            indexed = built_index  # Release any previous index outside the timed constructor.
            started = time.perf_counter()
            built_scan = ScanEngine(subset)
            scan_builds.append((time.perf_counter() - started) * 1000)
            scan = built_scan
        for query in queries:
            _require(indexed.select(query) == scan.select(query), "Benchmark query IDs differ.")
            _require(indexed.summary(query) == scan.summary(query), "Benchmark query statistics differ.")
        # Warm-up both paths, then alternate timing order to reduce order effects.
        index_times, scan_times = [], []
        for query in queries:
            indexed.summary(query)
            scan.summary(query)
        for repetition in range(repeats):
            engines = ((indexed, index_times), (scan, scan_times))
            if repetition % 2:
                engines = tuple(reversed(engines))
            for engine, timings in engines:
                started = time.perf_counter()
                for query in queries:
                    engine.summary(query)
                timings.append((time.perf_counter() - started) * 1000)
        index_ms, scan_ms = statistics.median(index_times), statistics.median(scan_times)
        index_select_times, scan_select_times = [], []
        for repetition in range(repeats):
            engines = ((indexed, index_select_times), (scan, scan_select_times))
            if repetition % 2:
                engines = tuple(reversed(engines))
            for engine, timings in engines:
                started = time.perf_counter()
                for query in queries:
                    engine.select(query)
                timings.append((time.perf_counter() - started) * 1000)
        index_build, scan_build = statistics.median(index_builds), statistics.median(scan_builds)
        saving_per_query = (scan_ms - index_ms) / len(queries)
        tracemalloc.start()
        memory_probe = AnalysisEngine(subset)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del memory_probe
        results.append({
            "record_count": size, "query_count": len(queries),
            "index_build_ms": index_build, "scan_build_ms": scan_build,
            "indexed_query_batch_ms": index_ms, "scan_query_batch_ms": scan_ms,
            "indexed_selection_batch_ms": statistics.median(index_select_times),
            "scan_selection_batch_ms": statistics.median(scan_select_times),
            "warm_query_speedup": scan_ms / index_ms if index_ms else None,
            "estimated_queries_to_amortize_extra_build": (
                math.ceil(max(0, index_build - scan_build) / saving_per_query) if saving_per_query > 0 else None
            ),
            "index_construction_peak_bytes": peak,
        })
    return {
        "python_version": platform.python_version(), "platform": platform.platform(),
        "repeats": repeats, "results": results,
        "method": "same deterministic rare/common singles, co-occurrences, unknown/all queries across prefix sizes; median warm batches; no result cache; separate build and memory measurements",
        "limits": "timings depend on hardware and query mix; full-ranking sorting is not claimed to speed up",
    }
