# Synthetic offline demonstration

`synthetic_ranked_match.json` is an intentionally synthetic, hand-checkable
eight-player example, not a Riot response and not research data. Its identifiers
start with `TEST_`, its set is `0`, and its version is `SYNTHETIC_TEST_VERSION`.
It demonstrates the fourth/fifth-place boundary, inactive trait handling, and
per-board deduplication of repeated items.

```powershell
python -m tft_explorer inspect data/demo/synthetic_ranked_match.json
```

Expected: eight records, four top-four records, one distinct active trait and one
distinct item. Never include this file in the substantive NA/Set 19 analysis.
The real-data fetching commands are documented in the root README; real responses
stay local. Actual collection evidence is prepared separately for the course
submission rather than published in this repository.
