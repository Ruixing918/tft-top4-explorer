# TFT Top-4 Explorer

A bilingual Streamlit tool for TFT champion/trait/item rankings and champion
equipment recommendations. The app has three navigation entries: rankings,
champion builds using standard equipment, and an artifact-to-carrier search.
Champion builds also supports an optional equipped-item combination query.

Rankings contain champions, regular traits, standard completed items, and artifacts.
Solo traits, emblems, Radiant items, components, support/utility items, consumables,
and set-specific rewards are excluded from the player-facing categories.

## Install and start

Python 3.11+; tested with Python 3.13.5. From the repository root on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
Expand-Archive -LiteralPath PATH_TO_PRIVATE_SNAPSHOT.zip -DestinationPath data/local/snapshot
.\.venv\Scripts\python.exe scripts/check_release.py
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Replace `PATH_TO_PRIVATE_SNAPSHOT.zip` with the actual archive path; quote paths
containing spaces. Open <http://127.0.0.1:8501>. The server binds to loopback.
On macOS/Linux use `.venv/bin/python` and `unzip` instead of `Expand-Archive`.

The private player-data snapshot contains four files: `manifest.json`,
`records.jsonl`, `unit_manifest.json`, and `units.jsonl`. Supply this archive and
its SHA-256 file to the grader through a course-private attachment or accessible
link. A local Windows path alone does not give another person access.

Installation initially needs internet access. Subsequent loading, tests, analysis
and interface use need neither network nor a Riot key. Missing data produces an
import message; the app never substitutes synthetic observations.

## Use the app

- **Rankings:** choose champions, regular traits, standard items, or artifacts;
  search names and order by top-four rate, average placement, or sample count.
  Default minimum support is 30 boards. Source IDs break exact ties.
- **Champion builds:** select a champion to see up to five standard completed items,
  ordered by average placement ascending by default.
- **Equipment pair query:** optionally select one standard item already equipped.
  Candidates must occur alongside it on the same copy of the selected champion.
  The selected item itself is not recommended again. Both the selected-item cohort
  and each recommended pair require at least 10 boards. **Include small samples**
  lowers this to 5 and marks 5-9-board rows. When there is no qualifying pair,
  it shows **Single-item reference** for that champion, excluding the selected item;
  these rows do not claim pair performance. An empty reference remains empty.

Build tables retain **Top-four change (pp)**. The reference is explained in the
column-header help, with no separate reference-rate display on the page.
Without an equipped item, the reference is all boards containing that champion.
With one selected, it is boards where that champion holds it. A fallback reference
returns to all boards containing the champion. Changes are percentage-point
differences, computed before rounding. Choose mean-rank order or change order.

- **Artifact carriers:** choose an Ornn artifact to see up to five champions who
  actually held it, ranked by average placement, top-four rate, or sample count.
  Default support is 3 boards per champion, adjustable down to 1. Rows below 10
  boards are marked small samples. Unknown/unobserved holders are not invented.
  Champion-specific artifact recommendation tabs are removed.

The framework's developer toolbar/menu is hidden with Streamlit's minimal-toolbar
configuration. It is not part of the project's data-exploration functionality.

A champion type counts once per player's board even when multiple copies exist.
Its separate copies retain separate loadouts, so an item on another copy does not
create a false pair. Board-level item rankings count each equipped ID once per
board. Average placement is lower-is-better; fourth place counts as top four.

Switch Chinese/English in the sidebar. Champion and equipped-item selections
survive switching. `TFT_SNAPSHOT_DIR` overrides the initial data folder and
`TFT_UI_LANG=en` starts in English. The sidebar also accepts another snapshot folder.

## Tests and evidence

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_analysis.py::test_falsification_contract_for_and_filters tests/test_builds.py::test_champion_and_item_filters_do_not_mix_other_champions_or_copies -q
.\.venv\Scripts\python.exe scripts/check_release.py
.\.venv\Scripts\python.exe scripts/evaluate_builds.py
```

The release check runs pytest, verifies the real data and independent board
analysis, and exercises the three interactions with network connections and key
lookup disabled. Its private output is `output/release/check.json`. Manually check
the browser layout as well; AppTest does not prove visual quality.

Equipment evaluation compares indexed IDs, placement summaries, and recommendation
order against an independent full scan. It covers every champion with selected
rare/common singles and actual same-copy pairs, plus recommendation checks across
up to 12 spread champions. The suite is finite, not exhaustive. Timing uses the
same query mix across complete-match prefixes, reports construction separately,
and does not cache results. Evidence stays under ignored `output/analysis/`.

Tests use hand-calculated synthetic fixtures only. They catch cross-champion and
cross-copy mixing, duplicated observations, wrong denominators, sorting, excluded
categories, missing/corrupt snapshots, and broken implementations that ignore
filters, merge copies, or reverse comparison groups. No test fixture populates the
real explorer.

## Obtain or rebuild real data

Public data-access code is provided; real participant responses and derived
results remain outside this public repository. To reproduce this exact study,
use the private frozen snapshot. Re-fetching later may not recover matches that
have left a player's available match history.

For a new collection, create `.env` from `.env.example` and put a valid Riot
development key after `RIOT_API_KEY=`. An environment variable takes precedence.
Keys/raw responses are ignored by Git. Then, from a fresh/empty data directory:

```powershell
python -m tft_explorer batch --platform na1 --riot-id "PlayerName#Tag" --target 1000
python -m tft_explorer freeze --output data/local/snapshot
python scripts/enrich_units.py --snapshot data/local/snapshot --raw-dir data/raw
python -m tft_explorer package --snapshot data/local/snapshot --output output/data/tft_player_snapshot.zip
```

The default eligibility scope is NA standard-ranked queue 1100, Set 19, match
timestamps UTC `[2026-12-01, 2026-12-08)`. `batch` has configurable platform/set/time,
call/player budgets and target. Resume it with `python -m tft_explorer batch --target
1000`; accepted raw details are cached, and local checkpoints prevent duplicates.
`freeze` and enrichment verify cached response hashes and do not use the API.
Freeze requires a new/empty output folder; enrichment does not overwrite existing
unit companions. For a new scope use a new collection state directory.

An older two-file board snapshot must be enriched from its matching local raw
responses before this version of the interface can use it. The unit manifest binds
the equipment file to the exact parent board hash. Do not mix different snapshots.

Legacy CLI inspection and raw-feature analysis remain available through
`python -m tft_explorer --help`. Their unfiltered source-ID rankings are technical
reproduction tools; the player-facing categories are defined by the public
allowlists in `data/catalog/classification.json`.

## Public names and classification

Full Riot Data Dragon catalogs supply 94 champion names and the complete item/trait
lists in English and Chinese. No sample-derived subset is published. Classification
is an explicit public allowlist: 36 standard completed items, 32 artifacts, and 28
regular traits. Seraphine's three progression traits are excluded along with the
`UniqueTrait` family; Mystical Instrument is excluded as a non-combat special trait.
Support items and team-size utility items are outside both requested item groups.
Unknown IDs are excluded from player-facing groups rather than guessed ordinary.

Refresh/rebuild public metadata without a key:

```powershell
python scripts/fetch_catalog.py --release 16.23.1
python scripts/build_classification.py
```

See [catalog sources and rules](data/catalog/README.md), [the full contract](SPEC.md),
[design evidence](docs/DESIGN.md), and [personal recording guide](docs/DEMO.md).

## Interpretation and course hand-in

This is a frozen convenience sample of final boards. It does not establish causal
equipment effects, predict a new game, control rank/economy/game state, or verify
an exact patch when the API version is a placeholder. Boards from a game and repeat
players are dependent. A support threshold is a product rule, not significance or
proof that a rare item is bad. These details belong in this documentation rather
than interrupting the player-facing page.

The repository includes SPEC, AI_LOG, pytest tests, modular domain classes, the
Streamlit interface, and real fetching code. Supply the private data archive and
record your own 3-5 minute screen explanation. The required order is three
interactions, DS&A/scan comparison, falsification sentence plus test run, then a
limitation. See the recording guide before submitting the repository and video.
