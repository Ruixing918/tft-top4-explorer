# Implementation and evaluation map

| Concern | Code | Meaningful checks |
| --- | --- | --- |
| Authenticated bounded real data | `api.py`, `collection.py`, `scope.py` | Retries, scope, checkpoints, complete matches, duplicates |
| Board-level domain | `ParticipantRecord`, `PlacementSummary` | Fourth-place boundary, exact denominators, duplicate equipment |
| Actual equipment ownership | `ChampionBoard`, `normalize_units` | Different champions and duplicate copies cannot form false pairs |
| Query DS&A | `ChampionEngine`, `InvertedIndex` | Smallest-posting intersections checked against independent scans |
| Recommendations | `ChampionEngine.recommend` | Same-copy pairs, support on each pair, exact mean, selected item excluded, at most five |
| Artifact holders | `ChampionEngine.carriers` | Item-only postings, actual holder, per-board deduplication, independent reverse scan |
| Public classification | `GameTaxonomy`, classification JSON | Radiant/emblem/support/unknown exclusion; Seraphine solo states |
| Offline reproduction | `snapshot.py`, `unit_snapshot.py` | Parent binding, hashes, board item unions, reference totals |
| Interface | `ui.py` | Ranking, champion recommendation, equipped-item query, bilingual state, insufficient data |

There are three navigation entries. A player can
compare rankings, select a champion to inspect item recommendations, then add an
already equipped item to query and rank combinations, or choose an artifact to
rank its actual holders. No separate generic feature
detail or present/absent comparison page is required for these flows.

For A-target planning, the project provides authenticated access/cleaning and domain
classes, a precise contract, discriminating tests, and a focused Streamlit workflow.
Complexity evidence measures repeated queries and construction at several scales;
the scan remains feasible and the scale tier must not be overstated. The teaching
team assesses all five rubric categories; this map does not award a grade.

Public metadata includes all source entries, not a subset selected by performance.
Real data/results are course-private. The app uses readable gameplay labels;
method/provenance/limitation details live in SPEC and README.
