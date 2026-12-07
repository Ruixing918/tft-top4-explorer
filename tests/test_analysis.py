"""Hand-calculated cases catch plausible statistical and set-query mistakes."""

import pytest

from tft_explorer.analysis import AnalysisEngine, FeatureKey, Query
from tft_explorer.baseline import ScanEngine
from tft_explorer.models import DataQualityError, ParticipantRecord


@pytest.fixture
def boards():
    """Invented boards: A ranks 1,2,4,5; X ranks 1,2,6,7; A AND Y ranks 4,5."""
    traits = [{"A", "Shared"}, {"A"}, {"B"}, {"A", "B"}, {"A"}, {"B"}, set(), {"C"}]
    items = [{"X"}, {"X", "Shared"}, {"Y"}, {"Y"}, {"Y"}, {"X"}, {"X"}, set()]
    return tuple(ParticipantRecord("TEST_MATCH", i + 1, frozenset(t), frozenset(e))
                 for i, (t, e) in enumerate(zip(traits, items)))


@pytest.mark.parametrize("engine_class", [AnalysisEngine, ScanEngine])
def test_statistics_have_hand_calculated_denominators_and_fourth_boundary(boards, engine_class):
    result = engine_class(boards).detail(FeatureKey("trait", "A"))
    assert result.summary.sample_count == 4
    assert result.summary.top4_count == 3
    assert result.summary.top4_rate == 0.75
    assert result.summary.placement_sum == 12
    assert result.summary.average_placement == 3
    assert result.summary.distribution == (1, 1, 0, 1, 1, 0, 0, 0)
    assert result.presence_rate == 0.5


def test_falsification_contract_for_and_filters(boards):
    """A plausible OR/union implementation would select five boards, not two."""
    query = Query(traits=("A",), items=("Y",))
    index, scan = AnalysisEngine(boards), ScanEngine(boards)
    assert index.select(query) == scan.select(query) == frozenset({3, 4})
    assert index.summary(query) == scan.summary(query)
    assert index.summary(query).top4_count == 1
    assert index.summary(query).average_placement == 4.5


def test_trait_and_item_ids_are_namespaced(boards):
    engine = AnalysisEngine(boards)
    assert engine.select(Query(traits=("Shared",))) == frozenset({0})
    assert engine.select(Query(items=("Shared",))) == frozenset({1})
    assert engine.select(Query(traits=("Shared",), items=("Shared",))) == frozenset()


def test_querying_does_not_modify_postings_or_count_repeated_predicates(boards):
    engine = AnalysisEngine(boards)
    key = FeatureKey("trait", "A")
    original = engine.index.postings[key]
    engine.select(Query(traits=("A", "A"), items=("Y",)))
    assert engine.index.postings[key] == original == frozenset({0, 1, 3, 4})
    assert engine.select(Query(traits=("A", "A"))) == engine.select(Query(traits=("A",)))
    with pytest.raises(TypeError):
        engine.index.postings[key] = frozenset()


@pytest.mark.parametrize("engine_class", [AnalysisEngine, ScanEngine])
def test_empty_queries_and_unknown_features_do_not_invent_zero_percent(boards, engine_class):
    engine = engine_class(boards)
    assert engine.summary().sample_count == 8
    assert engine.summary().top4_rate == 0.5
    empty = engine.summary(Query(traits=("UNKNOWN",)))
    assert empty.sample_count == empty.top4_count == 0
    assert empty.top4_rate is None and empty.average_placement is None
    assert empty.distribution == (0,) * 8
    detail = engine.detail(FeatureKey("item", "X"), Query(traits=("UNKNOWN",)))
    assert detail.cohort_size == 0 and detail.presence_rate is None
    assert engine.rank("trait", within=Query(traits=("UNKNOWN",)), min_samples=1) == ()


def test_minimum_support_prevents_a_rare_perfect_feature_leading_the_ranking(boards):
    engine = AnalysisEngine(boards)
    assert engine.detail(FeatureKey("trait", "Shared")).summary.top4_rate == 1
    rows = engine.rank("trait", min_samples=3)
    assert [row.feature.identifier for row in rows] == ["A", "B"]
    assert engine.rank("trait") == ()  # default minimum is 30, not an adaptive threshold


def test_top_k_is_applied_after_sorting_and_ties_are_stable(boards):
    engine = AnalysisEngine(boards)
    # Both Shared and A can lead under different support; source ID breaks exact ties.
    assert engine.rank("trait", min_samples=1, limit=1)[0].feature.identifier == "Shared"
    assert [r.feature.identifier for r in engine.rank("item", min_samples=3)] == ["Y", "X"]
    assert [r.feature.identifier for r in engine.rank("item", min_samples=3, order_by="average_placement")] == ["X", "Y"]
    assert [r.feature.identifier for r in engine.rank("item", min_samples=3, order_by="presence_rate")] == ["X", "Y"]
    tied = tuple(ParticipantRecord("TEST_TIES", i + 1, frozenset({"Z", "A"}), frozenset()) for i in range(2))
    assert [r.feature.identifier for r in AnalysisEngine(tied).rank("trait", min_samples=1)] == ["A", "Z"]


def test_ranking_does_not_sort_rounded_display_percentages():
    boards = []
    for name, total, top4 in (("Higher", 301, 201), ("Lower", 600, 400)):
        for position in range(total):
            boards.append(ParticipantRecord(
                f"TEST_ROUNDING_{name}_{position}", 1 if position < top4 else 5,
                frozenset({name}), frozenset(),
            ))
    for engine_class in (AnalysisEngine, ScanEngine):
        rows = engine_class(boards).rank("trait", min_samples=1)
        assert [row.feature.identifier for row in rows] == ["Higher", "Lower"]
        assert round(rows[0].summary.top4_rate * 100) == round(rows[1].summary.top4_rate * 100)


def test_feature_search_is_case_insensitive_and_keeps_namespaces(boards):
    engine = AnalysisEngine(boards)
    assert engine.search("trait", "sHaReD") == (FeatureKey("trait", "Shared"),)
    assert engine.search("item", "x") == (FeatureKey("item", "X"),)
    assert engine.search("trait", "not_present") == ()


def test_filtered_presence_rate_uses_filtered_cohort_not_entire_snapshot(boards):
    engine = AnalysisEngine(boards)
    result = engine.detail(FeatureKey("item", "Y"), Query(traits=("A",)))
    assert result.cohort_size == 4 and result.summary.sample_count == 2
    assert result.presence_rate == 0.5


@pytest.mark.parametrize("engine_class", [AnalysisEngine, ScanEngine])
def test_comparison_partitions_one_base_cohort_and_handles_missing_group(boards, engine_class):
    engine = engine_class(boards)
    result = engine.compare(FeatureKey("item", "X"), Query(traits=("A",)))
    assert result.present.sample_count == result.absent.sample_count == 2
    assert result.present.top4_count == 2 and result.absent.top4_count == 1
    assert result.rate_difference == 0.5
    one_sided = engine.compare(FeatureKey("trait", "A"), Query(traits=("A",)))
    assert one_sided.absent.sample_count == 0 and one_sided.rate_difference is None


@pytest.mark.parametrize("engine_class", [AnalysisEngine, ScanEngine])
def test_duplicate_observations_cannot_inflate_denominators(boards, engine_class):
    with pytest.raises(DataQualityError, match="Duplicate observation"):
        engine_class((*boards, boards[0]))


@pytest.mark.parametrize("options", [
    {"min_samples": 0}, {"min_samples": True}, {"limit": 0}, {"limit": -1}, {"order_by": "random"},
])
def test_invalid_ranking_options_fail_explicitly(boards, options):
    with pytest.raises(ValueError):
        AnalysisEngine(boards).rank("trait", **options)


def test_empty_dataset_has_no_features_and_no_fabricated_rates():
    engine = AnalysisEngine(())
    assert engine.select() == frozenset() and engine.rank("item") == ()
    assert engine.summary().top4_rate is None
    with pytest.raises(ValueError, match="not one string"):
        Query(traits="A")


def test_index_and_independent_scan_agree_on_every_pair_of_hand_features(boards):
    index, scan = AnalysisEngine(boards), ScanEngine(boards)
    for trait in ("A", "B", "C", "Shared", "UNKNOWN"):
        for item in ("X", "Y", "Shared", "UNKNOWN"):
            query = Query(traits=(trait,), items=(item,))
            assert index.select(query) == scan.select(query)
            assert index.summary(query) == scan.summary(query)
            for kind in ("trait", "item"):
                for order in ("top4_rate", "average_placement", "presence_rate", "sample_count"):
                    options = dict(within=query, min_samples=1, limit=None, order_by=order)
                    assert index.rank(kind, **options) == scan.rank(kind, **options)


def test_scan_sort_does_not_call_the_index_sort_helper(boards, monkeypatch):
    from tft_explorer import analysis

    def broken(*args):
        raise AssertionError("Broken indexed ranking helper")

    monkeypatch.setattr(analysis, "ranking_key", broken)
    assert ScanEngine(boards).rank("item", min_samples=3)[0].feature.identifier == "Y"
