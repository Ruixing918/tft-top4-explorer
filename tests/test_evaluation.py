"""Check that the eval rejects a plausible broken index and that CLI stays offline."""

import json

import pytest

from tft_explorer import evaluation
from tft_explorer.analysis import AnalysisEngine, CohortComparison, Query
from tft_explorer.evaluation import AnalysisMismatchError, benchmark, verify_analysis
from tft_explorer.snapshot import FrozenDataset, feature_totals
from test_analysis import boards


@pytest.fixture
def analysis_dataset(boards):
    return FrozenDataset(boards, {
        "records_sha256": "TEST_ONLY_NOT_A_REAL_SNAPSHOT",
        "expected_feature_totals": feature_totals(boards),
    })


def test_evaluation_passes_for_correct_implementations(analysis_dataset):
    result = verify_analysis(analysis_dataset)
    assert result["status"] == "passed"
    assert result["feature_detail_checks"] == 7
    assert result["ranking_checks"] > 0 and len(result["default_rankings_sha256"]) == 64
    assert result["comparison_checks"] == 28  # seven features in four contexts


def test_evaluation_rejects_an_index_that_ignores_filters(analysis_dataset, monkeypatch):
    class IgnoresFilters(AnalysisEngine):
        def select(self, query=Query()):
            return self.index.all_ids

    monkeypatch.setattr(evaluation, "AnalysisEngine", IgnoresFilters)
    with pytest.raises(AnalysisMismatchError, match="different observation IDs"):
        verify_analysis(analysis_dataset)


def test_evaluation_rejects_swapped_item_comparison_groups(analysis_dataset, monkeypatch):
    """Selection/rank can be right while the comparison labels are reversed."""
    class SwappedItemGroups(AnalysisEngine):
        def compare(self, feature, within=Query()):
            result = super().compare(feature, within)
            if feature.kind == "item":
                return CohortComparison(feature, result.absent, result.present)
            return result

    monkeypatch.setattr(evaluation, "AnalysisEngine", SwappedItemGroups)
    with pytest.raises(AnalysisMismatchError, match="comparison differs"):
        verify_analysis(analysis_dataset)


def test_benchmark_reports_build_and_warm_query_cost_without_speed_assertions(boards):
    result = benchmark(boards, sizes=[2, 4, 8], repeats=1)
    assert [row["record_count"] for row in result["results"]] == [2, 4, 8]
    for row in result["results"]:
        assert row["query_count"] > 1
        assert row["index_build_ms"] >= 0 and row["scan_build_ms"] >= 0
        assert row["indexed_query_batch_ms"] >= 0 and row["scan_query_batch_ms"] >= 0
        assert row["index_construction_peak_bytes"] > 0


def test_rank_cli_uses_real_loader_path_without_loading_a_key(analysis_dataset, monkeypatch, tmp_path):
    from tft_explorer import analysis_cli
    from tft_explorer import __main__ as cli

    monkeypatch.setattr(analysis_cli, "load_snapshot", lambda path: analysis_dataset)
    monkeypatch.setattr(cli, "get_api_key", lambda: pytest.fail("Analysis tried to read an API key"))
    output = tmp_path / "rank.json"
    assert cli.main(["rank", "--kind", "trait", "--min-samples", "3", "--top", "1", "--output", str(output)]) == 0
    result = json.loads(output.read_text())
    assert result["cohort_size"] == 8 and result["rows"][0]["identifier"] == "A"
    assert result["rows"][0]["sample_count"] == 4


def test_missing_real_snapshot_does_not_substitute_demo_data(monkeypatch, capsys):
    from tft_explorer import analysis_cli
    from tft_explorer.__main__ import main

    def missing(path):
        raise FileNotFoundError("Test missing file")

    monkeypatch.setattr(analysis_cli, "load_snapshot", missing)
    assert main(["rank", "--kind", "item"]) == 1
    assert "Real snapshot not found" in capsys.readouterr().out
