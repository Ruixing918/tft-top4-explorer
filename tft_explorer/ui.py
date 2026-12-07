"""Offline bilingual Streamlit exploration over one verified immutable snapshot."""

import hashlib
import json
import os
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from .analysis import AnalysisEngine, FeatureKey, Query, SORT_ORDERS
from .catalog import FeatureCatalog, is_unique_trait
from .snapshot import load_snapshot
from .ui_text import translate


ROOT = Path(__file__).resolve().parent.parent
TEAL, GOLD, MUTED = "#35D4B4", "#F2C76D", "#899CB7"
CSS = """
<style>
.block-container {max-width:1440px;padding-top:4.5rem;padding-bottom:2rem;}
.block-container [data-testid="stVerticalBlock"] {gap:.75rem;}
section[data-testid="stSidebar"] {border-right:1px solid #243247;}
h1 {letter-spacing:-.045em;font-weight:760!important;font-size:2.25rem!important;}
h2,h3 {letter-spacing:-.025em;}
.eyebrow {color:#35D4B4;font-size:.72rem;letter-spacing:.2em;font-weight:700;margin-bottom:.5rem;}
.hero-sub {color:#A9B8CC;font-size:1.02rem;margin:-.35rem 0 .65rem;}
.scope-line {color:#91A2BA;font-size:.8rem;line-height:1.7;margin-bottom:.65rem;}
.side-brand {font-size:1.35rem;font-weight:800;letter-spacing:-.04em;margin-bottom:.2rem;}
.side-brand span {color:#35D4B4;}
.side-note {color:#91A2BA;font-size:.75rem;margin-bottom:1.2rem;}
[data-testid="stMetricValue"] {font-weight:720;letter-spacing:-.03em;font-size:2rem;}
[data-testid="stMetricLabel"] {color:#A9B8CC;}
[data-testid="stAppDeployButton"] {display:none;}
div[data-testid="stDataFrame"] {border:1px solid #26354B;border-radius:10px;overflow:hidden;}
.app-footer {border-top:1px solid #243247;padding-top:1rem;color:#8193AD;font-size:.75rem;margin-top:2rem;}
@media (max-width:640px) {
  .block-container {padding-top:4.5rem;padding-left:1rem;padding-right:1rem;}
  h1 {font-size:1.9rem!important;}
  [class*="st-key-metrics_"] [data-testid="stHorizontalBlock"] {flex-wrap:wrap;gap:.65rem;}
  [class*="st-key-metrics_"] [data-testid="stColumn"] {
    flex:1 1 calc(50% - .65rem)!important;min-width:calc(50% - .65rem)!important;
    max-width:calc(50% - .3rem)!important;width:calc(50% - .65rem)!important;
  }
  [data-testid="stMetricValue"] {font-size:1.65rem;}
}
</style>
"""


def snapshot_signature(path: Path) -> str:
    """Content-based cache invalidation, including same-size/same-mtime changes."""
    digest = hashlib.sha256()
    for name in ("manifest.json", "records.jsonl"):
        digest.update(name.encode())
        digest.update((path / name).read_bytes())
    return digest.hexdigest()


@st.cache_resource(show_spinner=False, max_entries=2)
def load_resources(path: str, content_signature: str):
    """Reuse a verified dataset/index across reruns; query methods mutate neither."""
    if len(content_signature) != 64:
        raise ValueError("Invalid data-cache signature.")
    dataset = load_snapshot(Path(path))
    return dataset, AnalysisEngine(dataset.records)


def _rate(value):
    return "—" if value is None else f"{value * 100:.1f}%"


def _mean(value):
    return "—" if value is None else f"{value:.2f}"


def _starting(key, default):
    """Stable widget defaults for the current language, copied only at a switch."""
    return st.session_state.get("_translated_defaults", {}).get(key, default)


def _choice(widget, label, options, *, key, index=0, **kwargs):
    options = list(options)
    value = _starting(key, options[index] if options else None)
    initial = options.index(value) if value in options else index
    return widget(label, options, index=initial, key=key, **kwargs)


def _multi(widget, label, options, *, key, **kwargs):
    options = list(options)
    initial = [value for value in _starting(key, []) if value in options]
    return widget(label, options, default=initial, key=key, **kwargs)


def _clear_base_filters():
    """Reset only the base constraints, including defaults retained at translation."""
    for key in ("base_traits", "base_items"):
        st.session_state[key] = []
        st.session_state.get("_translated_defaults", {}).pop(key, None)


def _filter_caption(query, catalog, language, text):
    """Expose the denominator-defining AND conditions beside the current results."""
    if not query.keys:
        st.caption(text("all_boards"))
        return
    labels = [f"{text(key.kind)}: {catalog.label(key, language)}" for key in query.keys]
    st.caption(text("active_filters") + " · " + " AND ".join(labels))


def _metrics(values, key):
    with st.container(key=key):
        for column, (label, value) in zip(st.columns(len(values)), values):
            column.metric(label, value, border=True)


def _chart_style(chart):
    return chart.configure_view(strokeWidth=0).configure_axis(
        labelColor=MUTED, titleColor=MUTED, gridColor="#223148", domain=False,
        labelFont="sans-serif", titleFont="sans-serif",
    ).configure_legend(labelColor=MUTED, titleColor=MUTED)


def _table(rows, catalog, language, text, *, show_ids=False):
    values = []
    for position, row in enumerate(rows, 1):
        value = {
            text("position"): position, text("feature"): catalog.label(row.feature, language),
            text("sample_n"): row.summary.sample_count,
            text("top4"): None if row.summary.top4_rate is None else row.summary.top4_rate * 100,
            text("average"): row.summary.average_placement,
            text("presence"): None if row.presence_rate is None else row.presence_rate * 100,
        }
        if show_ids:
            value["ID"] = row.feature.identifier
        values.append(value)
    st.dataframe(
        pd.DataFrame(values), hide_index=True, use_container_width=True,
        column_config={
            text("position"): st.column_config.NumberColumn(width="small", format="%d"),
            text("sample_n"): st.column_config.NumberColumn(format="%d"),
            text("top4"): st.column_config.NumberColumn(format="%.1f%%"),
            text("average"): st.column_config.NumberColumn(format="%.2f"),
            text("presence"): st.column_config.NumberColumn(format="%.1f%%"),
        },
    )


def _distribution(summary, text):
    frame = pd.DataFrame({
        "placement": list(range(1, 9)), "count": list(summary.distribution),
        "group": [text("top_group")] * 4 + [text("bottom_group")] * 4,
    })
    chart = alt.Chart(frame).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("placement:O", title=text("placement")),
        y=alt.Y("count:Q", title=text("observations"), axis=alt.Axis(tickMinStep=1)),
        color=alt.Color("group:N", title=None, scale=alt.Scale(
            domain=[text("top_group"), text("bottom_group")], range=[TEAL, "#4A6281"],
        )), tooltip=[alt.Tooltip("placement:O", title=text("placement")), alt.Tooltip("count:Q", title=text("sample_n"))],
    ).properties(height=260)
    st.altair_chart(_chart_style(chart), use_container_width=True)


def _download(payload, text, name, key):
    st.download_button(
        text("download"), json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=name, mime="application/json", key=key,
    )


def _feature_options(engine, catalog, kind, language, needle=""):
    return sorted(
        [key.identifier for key in engine.search(kind) if catalog.matches(key, needle)],
        key=lambda identifier: (catalog.name(FeatureKey(kind, identifier), language).casefold(), identifier),
    )


def _rank_page(engine, catalog, language, text, base, records_sha):
    st.subheader(text("rank"))
    st.caption(text("rank_intro"))
    kind = _choice(st.radio, text("dimension"), ["trait", "item"], format_func=text, horizontal=True, key="rank_kind")
    controls = st.columns([2, 1, 1])
    order = _choice(controls[0].selectbox, text("sort"), SORT_ORDERS, format_func=text, key="rank_order")
    minimum = controls[1].number_input(text("minimum"), min_value=1, value=_starting("rank_min_samples", 30), step=10, key="rank_min_samples", help=text("minimum_help"))
    top = _choice(controls[2].selectbox, text("show_top"), [10, 20, 50, 100], index=1, key="rank_top")
    needle = st.text_input(text("search"), value=_starting("rank_search", ""), key="rank_search")
    hide_unique = False
    if kind == "trait":
        hide_unique = st.checkbox(text("hide_unique"), value=_starting("rank_hide_unique", False), key="rank_hide_unique", help=text("hide_unique_help"))
    else:
        st.caption(text("all_item_types"))
    show_ids = st.checkbox(text("source_ids"), value=_starting("rank_show_ids", False), key="rank_show_ids")
    rows = engine.rank(kind, within=base, min_samples=int(minimum), limit=None, order_by=order)
    eligible = [row for row in rows if catalog.matches(row.feature, needle) and not (hide_unique and is_unique_trait(row.feature))]
    rows = eligible[:top]
    st.caption(f'{text("matching_features")}: {len(eligible)} · {text("displayed_features")}: {len(rows)}')
    if not rows:
        st.info(text("no_rows"))
        return
    _table(rows, catalog, language, text, show_ids=show_ids)
    st.markdown("#### " + text("bar_title"))
    plot = pd.DataFrame({
        "label": [f"{i}. {catalog.label(row.feature, language)}" for i, row in enumerate(rows[:10], 1)],
        "rate": [row.summary.top4_rate for row in rows[:10]],
        "sample": [row.summary.sample_count for row in rows[:10]],
    })
    bars = alt.Chart(plot).mark_bar(color=TEAL, cornerRadiusEnd=4).encode(
        x=alt.X("rate:Q", title=text("top4"), scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format=".0%")),
        y=alt.Y("label:N", title=None, sort=None, axis=alt.Axis(labelLimit=300)),
        tooltip=[alt.Tooltip("label:N", title=text("feature")), alt.Tooltip("sample:Q", title=text("sample_n")), alt.Tooltip("rate:Q", title=text("top4"), format=".1%")],
    )
    rate = engine.summary(base).top4_rate
    chart = bars
    if rate is not None:
        rule = alt.Chart(pd.DataFrame({"rate": [rate]})).mark_rule(color=GOLD, strokeDash=[5, 4]).encode(x="rate:Q")
        chart = bars + rule
    st.altair_chart(_chart_style(chart.properties(height=max(210, len(plot) * 29))), use_container_width=True)
    st.caption(text("baseline"))
    _download({
        "records_sha256": records_sha, "traits": list(base.traits), "items": list(base.items),
        "minimum_support": minimum, "order_by": order, "hide_unique_traits": hide_unique,
        "name_search": needle, "kind": kind, "top": top, "language": language,
        "catalog_release": catalog.release, "matching_feature_count": len(eligible),
        "rows": [{**row.to_dict(), "display_name": catalog.label(row.feature, language)} for row in rows],
    }, text, "tft_rankings.json", "rank_download")


def _detail_page(engine, catalog, language, text, base):
    st.subheader(text("detail"))
    st.caption(text("detail_intro"))
    kind = _choice(st.radio, text("dimension"), ["trait", "item"], format_func=text, horizontal=True, key="detail_kind")
    needle = st.text_input(text("search"), value=_starting("detail_search", ""), key="detail_search")
    options = _feature_options(engine, catalog, kind, language, needle)
    if not options:
        st.info(text("no_search"))
        return
    identifier = _choice(st.selectbox,
        text("choose"), options, key=f"detail_feature_{kind}",
        format_func=lambda value: catalog.label(FeatureKey(kind, value), language),
    )
    feature = FeatureKey(kind, identifier)
    detail = engine.detail(feature, base)
    summary = detail.summary
    _metrics([(text("sample_n"), f"{summary.sample_count:,}"), (text("top4"), _rate(summary.top4_rate)),
              (text("average"), _mean(summary.average_placement)), (text("presence"), _rate(detail.presence_rate))], "metrics_detail")
    if not summary.sample_count:
        st.info(text("no_presence"))
    elif summary.sample_count < 30:
        st.info(text("small_sample"))
    st.markdown("#### " + text("distribution"))
    _distribution(summary, text)
    related_query = Query(
        traits=base.traits + ((identifier,) if kind == "trait" else ()),
        items=base.items + ((identifier,) if kind == "item" else ()),
    )
    related = engine.rank("item" if kind == "trait" else "trait", within=related_query, min_samples=1, limit=5, order_by="sample_count")
    if related:
        st.markdown("#### " + text("related"))
        _table(related, catalog, language, text)
    with st.expander(text("identification")):
        st.code(identifier, language=None)
        st.caption(catalog.name(feature, "en") + " / " + catalog.name(feature, "zh"))


def _compare_page(engine, catalog, language, text, base, records_sha):
    st.subheader(text("compare"))
    st.caption(text("compare_intro"))
    columns = st.columns(2)
    traits = _multi(columns[0].multiselect,
        text("extra_traits"), _feature_options(engine, catalog, "trait", language), key="compare_traits",
        format_func=lambda value: catalog.label(FeatureKey("trait", value), language),
    )
    items = _multi(columns[1].multiselect,
        text("extra_items"), _feature_options(engine, catalog, "item", language), key="compare_items",
        format_func=lambda value: catalog.label(FeatureKey("item", value), language),
    )
    query = Query(base.traits + tuple(traits), base.items + tuple(items))
    summary = engine.summary(query)
    st.markdown("#### " + text("combined"))
    _filter_caption(query, catalog, language, text)
    _metrics([(text("sample_n"), f"{summary.sample_count:,}"), (text("top4"), _rate(summary.top4_rate)),
              (text("average"), _mean(summary.average_placement))], "metrics_combined")
    if not summary.sample_count:
        st.info(text("no_cohort"))
        return
    kind = _choice(st.radio, text("comparison_feature"), ["trait", "item"], format_func=text, horizontal=True, key="compare_kind")
    options = _feature_options(engine, catalog, kind, language)
    if not options:
        st.info(text("no_search"))
        return
    identifier = _choice(st.selectbox,
        text("choose"), options, key=f"compare_feature_{kind}",
        format_func=lambda value: catalog.label(FeatureKey(kind, value), language),
    )
    comparison = engine.compare(FeatureKey(kind, identifier), query)
    for column, label, group in zip(st.columns(2), (text("present"), text("absent")), (comparison.present, comparison.absent)):
        with column.container(border=True):
            st.markdown("#### " + label)
            st.metric(text("sample_n"), f"{group.sample_count:,}")
            st.metric(text("top4"), _rate(group.top4_rate))
            st.caption(text("average") + ": " + _mean(group.average_placement))
    difference = comparison.rate_difference
    st.metric(text("difference"), "—" if difference is None else f"{difference * 100:+.1f} " + text("points"))
    if difference is None:
        st.info(text("empty_group"))
    elif min(comparison.present.sample_count, comparison.absent.sample_count) < 30:
        st.info(text("small_sample"))
    plot = []
    for label, group in ((text("present"), comparison.present), (text("absent"), comparison.absent)):
        if group.sample_count:
            plot.extend({"placement": i, "rate": count / group.sample_count, "group": label}
                        for i, count in enumerate(group.distribution, 1))
    st.markdown("#### " + text("within_group"))
    chart = alt.Chart(pd.DataFrame(plot)).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=alt.X("placement:O", title=text("placement")), xOffset="group:N",
        y=alt.Y("rate:Q", title=None, axis=alt.Axis(format=".0%")),
        color=alt.Color("group:N", title=None, scale=alt.Scale(domain=[text("present"), text("absent")], range=[TEAL, GOLD])),
        tooltip=[alt.Tooltip("group:N", title=text("feature")), alt.Tooltip("placement:O", title=text("placement")), alt.Tooltip("rate:Q", title=text("presence"), format=".1%")],
    ).properties(height=270)
    st.altair_chart(_chart_style(chart), use_container_width=True)
    st.caption(text("nonrandom"))
    _download({"records_sha256": records_sha, "traits": list(query.traits), "items": list(query.items), **comparison.to_dict()},
              text, "tft_comparison.json", "compare_download")


def main():
    st.set_page_config(page_title="TFT Top-4 Explorer", page_icon="📊", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    st.sidebar.markdown('<div class="side-brand">TFT <span>TOP-4</span></div><div class="side-note">SI 507 · DATA EXPLORER</div>', unsafe_allow_html=True)
    default_language = os.environ.get("TFT_UI_LANG", "zh")
    language = st.sidebar.selectbox("Language / 语言", ["zh", "en"], index=1 if default_language == "en" else 0,
                                    format_func=lambda value: "简体中文" if value == "zh" else "English", key="ui_language")
    if st.session_state.get("_last_language") not in (None, language):
        st.session_state["_translated_defaults"] = {
            key: st.session_state[key] for key in st.session_state
            if not key.startswith("_") and key != "ui_language"
        }
    st.session_state["_last_language"] = language
    text = lambda key: translate(language, key)
    settings = st.sidebar.expander(text("settings"))
    folder = settings.text_input(text("folder"), value=_starting("snapshot_folder", os.environ.get("TFT_SNAPSHOT_DIR", "data/local/snapshot")),
                                 help=text("folder_help"), key="snapshot_folder")
    path = Path(folder).expanduser()
    if not path.is_absolute():
        path = ROOT / path
    try:
        signature = snapshot_signature(path)
        with st.spinner(text("loading")):
            dataset, engine = load_resources(str(path.resolve()), signature)
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.title("TFT Top-4 Explorer")
        missing = isinstance(error, FileNotFoundError)
        st.error(text("missing") if missing else text("invalid"))
        st.write(text("missing_body") if missing else text("invalid_body"))
        st.code("Expand-Archive PATH_TO_PRIVATE_SNAPSHOT.zip -DestinationPath data/local/snapshot\npython -m tft_explorer verify-data", language="powershell")
        with st.expander(text("diagnostics")):
            st.text(str(error))
        return
    try:
        catalog = FeatureCatalog.from_file(ROOT / "data/catalog/features.json")
    except (OSError, ValueError, TypeError):
        catalog = FeatureCatalog()
        st.warning(text("catalog_fallback"))
    mode = _choice(st.sidebar.radio, text("navigate"), ["rank", "detail", "compare"], format_func=text, key="mode")
    with st.sidebar.expander(text("filters")):
        base_traits = _multi(st.multiselect, text("required_traits"), _feature_options(engine, catalog, "trait", language), key="base_traits",
                                    format_func=lambda value: catalog.label(FeatureKey("trait", value), language))
        base_items = _multi(st.multiselect, text("required_items"), _feature_options(engine, catalog, "item", language), key="base_items",
                                   format_func=lambda value: catalog.label(FeatureKey("item", value), language))
        st.caption(text("and_help"))
        st.button(text("clear_filters"), key="clear_base_filters", on_click=_clear_base_filters,
                  disabled=not (base_traits or base_items))
    base = Query(tuple(base_traits), tuple(base_items))
    summary = engine.summary(base)
    scope = dataset.manifest["scope"]
    start = datetime.fromtimestamp(scope["start_time"], timezone.utc).strftime("%Y-%m-%d")
    end = datetime.fromtimestamp(scope["end_time"], timezone.utc).strftime("%Y-%m-%d")
    settings.caption(text("verified"))
    settings.caption(text("labels"))
    settings.caption(f"Riot Data Dragon · {catalog.release}")
    st.markdown(f'<div class="eyebrow">OFFLINE EXPLORER / SET {int(scope["set_number"])}</div>', unsafe_allow_html=True)
    st.title("TFT Top-4 Explorer")
    st.markdown('<div class="hero-sub">' + escape(text("tagline")) + '</div>', unsafe_allow_html=True)
    scope_name = text("scope") if scope["platform"] == "na1" else text("scope_euw")
    st.markdown('<div class="scope-line">' + escape(f'{scope_name} · UTC [{start}, {end}) · {text("unknown_patch")}') + '</div>', unsafe_allow_html=True)
    _metrics([(text("matches"), f"{dataset.manifest['match_count']:,}"), (text("boards"), f"{len(dataset.records):,}"),
              (text("selected"), f"{summary.sample_count:,}"), (text("cohort_rate"), _rate(summary.top4_rate))], "metrics_overview")
    _filter_caption(base, catalog, language, text)
    st.caption(text("association"))
    st.divider()
    if mode == "rank":
        _rank_page(engine, catalog, language, text, base, dataset.manifest["records_sha256"])
    elif mode == "detail":
        _detail_page(engine, catalog, language, text, base)
    else:
        _compare_page(engine, catalog, language, text, base, dataset.manifest["records_sha256"])
    with st.expander(text("about")):
        st.write(text("convenience"))
        st.write(text("labels"))
        st.caption("SHA-256: " + dataset.manifest["records_sha256"])
    st.markdown('<div class="app-footer">' + escape(text("footer")) + '</div>', unsafe_allow_html=True)
