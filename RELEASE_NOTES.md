# Completion iterations - December 7, 2026

## Current refinement - artifacts to carriers

- Removed the sparse per-champion artifact tab. A dedicated Artifact carriers page
  now ranks actual holders of a selected artifact, with a sample floor adjustable
  from 1 and default 3; rows below 10 are marked small samples.
- Removed the separate reference top-four-rate caption. The change column remains
  in standard equipment builds, with its actual reference in column help.
- Hid Streamlit's development/maintenance menu through minimal toolbar settings.
- Added reverse-query ownership/deduplication tests, UI flow coverage and independent
  scan comparison. The same four-file real snapshot continues to work.

## Current refinement - sparse queries and top-four change

- Equipment recommendations use support 10 by default and optional support 5,
  marking 5-9-board rows as small samples; leaderboard support remains 30.
- Pair-empty categories show labeled single-item references, without judging an
  unsupported item as bad or presenting single-item rates as pair performance.
- Added cohort-aware top-four change in percentage points and exact change sorting.
  A fallback restores the whole-champion reference; the equipped item remains selected.
- Standard/artifact lists use full-width tabs. No new matches were collected.

## Current revision - player-directed champion builds

- Replaced repeated provenance/caveat banners with a short game introduction and
  project purpose. Removed generic detail/comparison navigation.
- Kept rankings and added champion rankings, positive regular-trait/ordinary-item/
  artifact categories. Excluded solo traits and unwanted item families.
- Replaced generic comparisons with champion equipment recommendations and an
  optional already-equipped standard item. Enriched existing matches with actual
  copy loadouts; no additional data collection.
- Bound unit data to the original board snapshot, added same-copy ownership tests,
  independent recommendation verification, and current recording/reproduction docs.

The passes below describe the preceding version; current behavior is defined by
SPEC.md and the player-directed revision above.

These are three refinement passes on the existing collector, analysis engine, and
Streamlit app, not three different datasets. No recorded observations are altered
to improve a displayed ranking.

## Pass 1 - Correctness and naming

- Display `DA_<name>19_UniqueTrait` as `<name>` throughout the interface, preserving
  exact source identities for indexing and reproduction.
- Compare present/absent statistics for every observed trait and item in the eval
  contexts, instead of only a small prefix of features.
- Add a mutation test that reverses item comparison groups: correct selection and
  ranking alone cannot make that broken implementation pass.

## Pass 2 - Exploration clarity

- Show the denominator-defining base filters beside results, and the full combined
  predicates inside comparisons.
- Add a clear-base action that also clears defaults retained during translation.
- Show eligible versus displayed ranking counts. Add display names and settings to
  JSON exports while retaining exact IDs and input checksums.

## Pass 3 - Reproduction and hand-in

- Add an offline release checker covering pytest, verified real data, independent
  analysis comparisons, and all three interface modes with network/API lookup off.
- Document design/rubric evidence, a timed personal recording guide, and exact
  fresh-environment commands.
- Prepare separate local course materials and the private snapshot. Public code
  remains free of credentials, raw participant payloads, and real-data evidence.
