# AI assistance log

Concise entries summarize the principal assistance and design decisions.

## 2026-12-07 — Requirements and initial data-access implementation

- Asked Codex to interpret the course requirements, evaluate a TFT traits/items
  top-four explorer, and start with small, reviewable steps.
- Kept the bounded, post-game analysis scope and the planned inverted-index versus
  full-scan comparison. Started with a small collector and offline quality checks
  before implementing rankings.
- Limited the initial platforms to NA/EUW and kept credentials/raw responses local.
  Corrected a local key mismatch and added an explicit project User-Agent after
  HTTP 403 responses. Verified live data access and kept real responses local.
  Precise patch filtering remains unsupported when the reported version is unknown.
- Used Codex to draft the statistical contract and the combined proposal/check-in.
  Kept per-board item deduplication, an explicit NA/Set 19/time-window scope, and
  honest separation of completed work from planned rankings and interface work.
  Kept an identifier-free real specimen locally. The public repository instead
  supplies fetching code and a labeled synthetic demo. The check-in PDF and real
  progress output remain local for direct course submission.
- Added batch collection and offline snapshot verification with Codex. Kept
  explicit cohort filters, per-match deduplication, resumable queues, and a scan
  of integer feature totals for reproducibility; real payloads remain local.
  Verified the private snapshot in a fresh clone with credentials absent and
  network connections disabled. Rankings and the interface remain future work.
- Implemented indexed analysis with Codex and kept a separate scan reference.
  Retained exact-rate sorting, hand-calculated edge cases, a broken-index check,
  and separate construction/warm-query measurements. The interface is next.
- Built the bilingual Streamlit views with Codex and checked real-data navigation.
  Kept labels separate from IDs, cached the verified index, and fixed language
  switching so the selected dataset and filters do not reset.
- Applied the requested Set 19 unique-trait display-name cleaning with Codex;
  preserved original feature IDs and statistics.

## 2026-12-07 - Completion and three refinement passes

- Asked Codex to finish autonomously and refine the project three times. Kept
  the bounded real-data scope; expanded comparison verification to both feature
  namespaces and added a broken implementation that swaps item groups.
- Kept explicit active-filter labels, a clear-base action, and reproducible export
  settings. Changed the reset behavior to clear saved translation defaults so old
  filters cannot reappear. Used synthetic fixtures for this interface check.
- Used Codex to finalize documentation, private analysis/hand-in materials, and an
  offline release checker. Kept a fresh virtual environment and clone check rather
  than assuming the developer environment was sufficient. Heavy implementation
  assistance is recorded here; the student must understand the code and record
  the required personal explanation. No AI narration substitutes for that defense.

## 2026-12-07 - Player-directed redesign

- The user rejected verbose interface caveats and generic detail/comparison pages,
  and requested a game introduction, category-filtered rankings and champion builds.
  Kept that direction; moved methods/limitations into documentation.
- Researched public Riot names and solo-trait/item categories. Kept positive
  ordinary/artifact allowlists, excluding solo traits (including Seraphine states),
  Radiant/emblem/support/utility entries; retained exact identities for provenance.
- Reused existing real raw matches to enrich actual champion-copy loadouts instead
  of collecting more data. Changed recommendation counting to same-copy equipment,
  added an independent scan and cross-owner/cross-copy falsification cases, and
  updated offline reproduction to require the four-file snapshot.

## 2026-12-07 - Sparse equipment queries and rate changes

- The user requested one implemented revision after reviewing sparse low-cost
  champion coverage. Kept the existing real snapshot and changed recommendation
  support from 30 to 10, with an explicit 5-9-board opt-in marker.
- Restored top-four changes with an explicit cohort baseline and exact sorting.
  Changed empty pair results to labeled same-champion single-item references;
  reset their baseline and removed unsupported crafting judgments. Used full-width
  item-category tabs so the added change column remains readable.
- Added hand-calculated baseline/sort/fallback checks and extended independent
  scan verification to both support floors and ranking orders.

## 2026-12-07 - Reverse artifact exploration and simpler controls

- The user requested artifact-to-champion recommendations because forward artifact
  queries were too sparse. Kept exact holder ownership and added immutable item-only
  postings, a separate carrier page, a configurable minimum (default 3), and a scan
  check. No new matches were collected and no missing holders were invented.
- Removed the separate reference-rate caption; kept the requested top-four change
  with its actual reference described in column help. Hid the framework developer
  menu through official configuration after explaining its maintenance functions.

## 2026-12-07 - Real sample expansion

- The user requested more real matches. Used Codex to resume the existing scoped,
  deduplicated collection, retaining request pacing, retries and atomic checkpoints.
  A local transport wrapper reused HTTPS connections; filtering was unchanged.
- Compared equipment-query support at fixed thresholds and checked the expanded
  four-file snapshot with credentials and network access disabled. Retained the
  original snapshot; collection results and reproducible data stay course-private.
