"""App-level flows use a deliberately invented eight-board fixture, never Riot data."""

import hashlib
import json
import os
from pathlib import Path

import pytest

pytest.importorskip("streamlit", reason="Install requirements.txt to run interface tests")
from streamlit.testing.v1 import AppTest

from tft_explorer.scope import AnalysisScope
from tft_explorer.snapshot import feature_totals
from tft_explorer.storage import canonical_bytes, write_json_atomic
from test_analysis import boards


APP = Path(__file__).resolve().parent.parent / "app.py"


@pytest.fixture
def ui_snapshot(tmp_path, boards, monkeypatch):
    """Serialize test boards in the snapshot schema solely to exercise UI loading."""
    rows = [{
        "record_id": f"NA1_TEST_UI:{record.placement}", "match_id": "NA1_TEST_UI",
        "placement": record.placement, "active_traits": sorted(record.active_traits),
        "items": sorted(record.items), "game_datetime": 1796342400000,
        "queue_id": 1100, "set_number": 19, "reported_version": "TEST_UI_ONLY",
    } for record in boards]
    encoded = b"".join(canonical_bytes(row) for row in rows)
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    (snapshot / "records.jsonl").write_bytes(encoded)
    write_json_atomic(snapshot / "manifest.json", {
        "schema_version": 1, "data_kind": "real_api_snapshot", "normalization": "per_board_feature_presence_v1",
        "scope": AnalysisScope().to_dict(), "records_file": "records.jsonl",
        "records_sha256": hashlib.sha256(encoded).hexdigest(), "source_matches": {"NA1_TEST_UI": {}},
        "match_count": 1, "record_count": 8, "top4_count": 4,
        "expected_feature_totals": feature_totals(boards),
    })
    monkeypatch.setenv("TFT_SNAPSHOT_DIR", str(snapshot))
    monkeypatch.setenv("TFT_UI_LANG", "en")
    monkeypatch.delenv("RIOT_API_KEY", raising=False)
    return snapshot


def test_missing_snapshot_is_clear_and_never_falls_back_to_demo(tmp_path, monkeypatch):
    monkeypatch.setenv("TFT_SNAPSHOT_DIR", str(tmp_path / "missing"))
    monkeypatch.setenv("TFT_UI_LANG", "en")
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    assert "No usable real-data snapshot" in app.error[0].value
    assert len(app.dataframe) == 0


def test_rank_controls_apply_support_kind_and_base_cohort(ui_snapshot):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception and len(app.dataframe) == 0  # default support 30 excludes tiny test data
    app.number_input(key="rank_min_samples").set_value(3).run()
    table = app.dataframe[0].value
    assert list(table["Feature"]) == ["A", "B"]
    assert list(table["Sample n"]) == [4, 3]
    assert list(table["Top-four rate"]) == pytest.approx([75, 100 * 2 / 3])
    app.radio(key="rank_kind").set_value("item").run()
    assert list(app.dataframe[0].value["Feature"]) == ["Y", "X"]
    app.multiselect(key="base_traits").set_value(["A"]).run()
    assert not app.exception and len(app.dataframe) == 0  # each item now has support less than 3
    assert any(metric.label == "Selected boards" and metric.value == "4" for metric in app.metric)


def test_detail_and_comparison_show_correct_conditional_groups(ui_snapshot):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.radio(key="mode").set_value("detail").run()
    app.selectbox(key="detail_feature_trait").set_value("A").run()
    assert not app.exception
    assert any(metric.label == "Sample n" and metric.value == "4" for metric in app.metric)
    assert any(metric.label == "Top-four rate" and metric.value == "75.0%" for metric in app.metric)
    app.radio(key="mode").set_value("compare").run()
    app.multiselect(key="compare_traits").set_value(["A"]).run()
    app.radio(key="compare_kind").set_value("item").run()
    app.selectbox(key="compare_feature_item").set_value("X").run()
    assert not app.exception
    assert any(metric.label.startswith("Top-four rate difference") and metric.value.startswith("+50.0") for metric in app.metric)
    app.multiselect(key="compare_items").set_value(["X"]).run()
    assert not app.exception and any("At least one group is empty" in info.value for info in app.info)


def test_language_switch_and_empty_combination_do_not_crash(ui_snapshot):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.radio(key="mode").set_value("compare").run()
    app.multiselect(key="compare_traits").set_value(["C"]).run()
    app.selectbox(key="ui_language").set_value("zh").run()
    assert not app.exception
    assert app.radio(key="mode").value == "compare"
    assert app.multiselect(key="compare_traits").value == ["C"]
    assert app.text_input(key="snapshot_folder").value == str(ui_snapshot)
    app.multiselect(key="compare_items").set_value(["X"]).run()
    assert not app.exception
    assert any("没有匹配的阵容" in info.value for info in app.info)


def test_clearing_translated_base_filters_restores_full_denominator(ui_snapshot):
    """Cleared constraints must not return from saved language-switch defaults."""
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.multiselect(key="base_traits").set_value(["A"]).run()
    app.selectbox(key="ui_language").set_value("zh").run()
    assert app.multiselect(key="base_traits").value == ["A"]
    app.button(key="clear_base_filters").click().run()
    assert not app.exception
    assert app.multiselect(key="base_traits").value == []
    assert any(metric.label == "当前筛选" and metric.value == "8" for metric in app.metric)
    app.selectbox(key="ui_language").set_value("en").run()
    assert app.multiselect(key="base_traits").value == []
    assert any("All boards" in caption.value for caption in app.caption)


def test_same_size_same_mtime_data_change_invalidates_cached_engine(ui_snapshot):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception and not app.error
    path = ui_snapshot / "records.jsonl"
    stat = path.stat()
    original = path.read_bytes()
    edited = original.replace(b'"A"', b'"Z"', 1)
    assert edited != original and len(edited) == len(original)
    path.write_bytes(edited)
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    app.run()
    assert not app.exception and "integrity checks" in app.error[0].value
