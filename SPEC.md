# TFT Top-4 Explorer - system contract

**Status: implemented contract, December 7, 2026.** Scoped batch collection,
deduplication, bounded participant-history discovery, checkpoints, offline
snapshots, indexed rankings/details/queries/comparisons, an independent scan,
and correctness/performance evaluation are implemented. Both CLI and bilingual
Streamlit expose the three exploration modes. A release-check script verifies the
real snapshot, independent reference results, and all three offline views.

## 1. Purpose, inputs, outputs, and limits

Explore associations between recorded final-board traits/items and top-four
finishes in a bounded North American TFT standard-ranked sample. Initial analysis
scope: platform `na1`, queue `1100`, Set `19`, and match timestamps in the UTC window
`2026-12-01T00:00:00Z <= game_datetime < 2026-12-08T00:00:00Z`.
The collection target is configurable (initially 1,000 unique matches), subject to
API availability; actual accepted counts are stored in the private manifest. The EUW collector remains
available for access checks but EUW records will not be mixed into the NA analysis.

Inputs: locally cached Riot match JSON. An identifier-free real specimen is kept
locally for inspection; the public repository contains collector code and synthetic
demo/test data, not real participant payloads or real-match progress evidence.
Implemented CLI/Streamlit outputs: (1) trait/item rankings,
(2) searchable feature details with placement distribution, and (3) combined
filters and cohort comparisons. Combined queries exercise the inverted index.

This is a historical sample explorer. It does not estimate causal effects,
guarantee a future finish, represent a random sample of the whole server, or
reconstruct mid-game choices. Matches found through selected seed players are a
convenience sample; all eight accepted participants are retained. Observations
from the same match, and repeated appearances by the same player, are dependent.
Unique traits and special equipment can occur predominantly in strong final
boards. An unadjusted high rate is not evidence that acquiring the feature causes
that advantage; the first version does not control for game-state differences.
Discovery is breadth-first, capped at 100 history IDs per player and 10,000
discovered players; each invocation also has configurable API-call/player limits.

## 2. Data contract and statistical definitions

### Sources and provenance

- **Riot Account API:** resolve a complete `gameName#tagLine` to a PUUID for history
  lookup. Account identifiers are used for collection, not shown in analysis.
- **Riot TFT Match API v1:** fetch recent IDs and full match responses through the
  `americas` routing host. Real data, not generated observations, populate results.
- **Public Riot Data Dragon names:** complete trait/item catalogs for release
  `16.23.1` in `en_US` and `zh_CN`, bundled under `data/catalog/`. Exact `id`/`name`
  pairs label features without changing observations or merging IDs. Images are
  not fetched. Source URLs, versions, assembly time, and semantic hashes record
  provenance. Missing names fall back to IDs; duplicate names retain ID qualifiers.
  The display release does not establish a match's exact patch. Public catalogs
  retain all source entries, not just features observed in the private sample.
- Documentation: <https://developer.riotgames.com/api-details/tft-match-v1>
  and <https://developer.riotgames.com/docs/portal>.
- Raw responses remain local under `data/raw/`; each downloaded match has a
  provenance sidecar with source, routing, match ID, and UTC fetch time. A
  whitelisted, identifier-free specimen remains local under `data/sample/`.
  Neither folder is published. `data/demo/` is explicitly synthetic and must
  never populate substantive rankings or be reported as downloaded match data.

| Field | Meaning and handling |
| --- | --- |
| `metadata.match_id` | Match identity; use once in a dataset. Identical duplicates are skipped; conflicting copies must be flagged rather than silently merged. |
| `info.queue_id` | Accept standard-ranked `1100` only. Do not infer mode from number of players. |
| `info.tft_set_number` | Require Set 19 in batch collection and snapshots. The quick `inspect` command checks board quality only; it is also used for the separate synthetic demo. |
| `info.game_datetime` | Match timestamp in milliseconds since Unix epoch; use for the explicit UTC analysis window. |
| `info.game_version` | Retain the reported string. A placeholder such as `TFT Unreal Version ?.?.?.?` means exact patch is unknown. Do not relabel it using the collection date. The window may span balance changes. |
| `participants[].placement` | An integer, excluding booleans, from 1 to 8. Accept eight participants only when placements 1-8 occur exactly once. |
| `traits[].name`, `tier_current` | Preserve the source identifier; include a trait only when its integer activation tier is positive. Omitted zero-valued activation means inactive. First-version rankings combine active tiers of the same trait; they do not claim a specific unit threshold. |
| `units[].itemNames` | Preserve nonempty string identifiers. Deduplicate across the whole final board. Missing/empty item lists mean no recorded equipped item unless numeric `items` indicate an unsupported mapping. |
| `units[].character_id`, `tier`, `rarity` | Retain in the real specimen for future inspection; not used as causal controls or hero-specific recommendations in the first version. |

The current conservative gate rejects a whole match when any participant has
missing/empty units or traits, malformed relevant fields, or numeric-only item
IDs without usable names. Such exclusions can remove legitimate unusual boards;
they are not proof that the match itself was invalid. The batch collector records
excluded counts and reasons. Unsupported fields are never filled with invented
observations. Display-name cleaning removes the exact `DA_` prefix and
`19_UniqueTrait` suffix from matching trait IDs, so `DA_Teemo19_UniqueTrait`
displays as `Teemo` in both languages, ahead of localized catalog labels. The
source ID remains intact in normalized records, indexing, filters, and exports.
Other unknown feature IDs remain IDs; display labels never merge IDs.

### Observation and counting rules

One observation is **one player's final board in one accepted match**, uniquely
identified by `(match_id, placement)` after complete-match validation. A feature
means an activated trait or a distinct equipped item identifier. The first version
includes all reported equipped item types; it does not merge components, standard,
radiant, or artifact items or assert that they are directly comparable.

For a selected cohort C and feature f:

- `n`: number of records in C that contain f; a board counts at most once for f.
- `top4_count`: those n records whose placement is at most 4; fourth counts.
- `top4_rate = top4_count / n`.
- `average_placement = sum(placement) / n`.
- `presence_rate = n / len(C)`; percentages across different features need not sum
  to 100 because a board can contain multiple features.
- Empty denominators produce no percentage/mean (`None`, displayed as unavailable),
  never zero or an exception. Placement distribution has eight count bins.

Default ranking eligibility: `n >= 30`; the threshold is a positive integer the
user can change. This is a display rule, not a guarantee of statistical certainty.
Sort by top-four rate descending, sample count descending, then source ID ascending.
Rank before taking the requested top k. Round only for display. If no feature
qualifies, report that explicitly. The one-match specimen is for reproducibility,
not a basis for recommendations.
Alternative orders are average placement ascending, or presence/sample count
descending; ties use support descending then ID ascending. Exact rational values
are used for rate/mean ordering. Details may show a low-support feature even when
it is ineligible for a ranking. An unknown feature has count zero but no top-four
rate or mean; its presence is zero only when the base cohort is nonempty.

Combined filters use AND semantics: every chosen trait/item must occur on the
same board. No filters select all records in scope. Unknown IDs yield an empty
cohort. Comparisons must show both sample sizes and the exact filters; they remain
descriptive and do not imply equipment causes the observed difference.

### Snapshot implementation and final real-data reproduction acceptance

`freeze` creates a snapshot from exactly the accepted collection catalog, while
`verify-data` loads it without a live key or network request. Analysis commands use
this loader by default, as does Streamlit. Synthetic fixtures remain a
separate test/demo track and never replace missing analysis data.

The implemented snapshot package contains normalized real records, a schema version,
the scoped match-time window, source/fetch provenance, cleaning/filtering rules,
accepted/excluded counts, and SHA-256 file checksums. Account identifiers and API
keys are excluded. The package will remain outside the public repository and be
provided through a course-private submission channel; access for the grader must
be checked before final hand-in. Public fetching code remains the alternate path
for refreshing data, not the only way to reproduce submitted results.

README instructions specify how to place/extract the snapshot in ignored
`data/local/` and verify it. Snapshot/CLI paths use Python's standard library.
Streamlit dependencies are pinned in `requirements.txt`; README provides install,
test, and interface-start commands.
Integrity and schema checks fail when data is missing or altered. Expected global
counts and per-feature sample/top-four counts and placement sums are frozen in
the private manifest and checked on load. `verify-analysis` also creates a stable
SHA-256 fingerprint of default rankings in its private evidence JSON.

Final acceptance: from a fresh clone plus that package, with no `.env` or API key
and no network access during analysis, the grader can load the real data, pass
the correctness checks, and reproduce the documented statistics and rankings.
Timing measurements may vary by hardware and are not expected to match exactly.
The initial one-match local specimen is only an access check. The submitted
snapshot must be made from the completed collection; grader access and final
interface/ranking reproduction are checked by `scripts/check_release.py`. Private
archive access and the student's narrated recording remain final hand-in tasks.

### Streamlit behavior

The sidebar selects rankings, feature details, or combined filters/comparison.
Base trait/item filters apply across modes; constraints are AND on the same board.
The active base predicates are visible beside results; clearing them restores the
unfiltered base without resetting the page. Combined comparisons show their full
base-plus-additional predicates separately.
Ranking search and the unit-specific-trait display filter apply before the shown
top k, without changing the base cohort or rates. The suffix filter identifies
only trait IDs ending `_UniqueTrait`; item types are not automatically classified
or merged. A caption reports eligible and displayed feature counts. Ranking
downloads include source IDs, display names, language/catalog release, filters,
support threshold, order, and requested top k. Charts format backend statistics for display. Comparisons show both
sample sizes, within-group placement proportions, and differences in percentage
points; empty groups cannot produce a difference.

The interface defaults to Simplified Chinese and also supports English. Language
switches preserve active view, folder, and filters. Missing/corrupt real data shows
recovery instructions rather than a synthetic fallback. Missing public names show
IDs. Real-result JSON downloads are local outputs, not public uploads.

`st.cache_resource` reuses a verified dataset and read-only query index. Its key
hashes actual manifest/record bytes; same-size/same-mtime changes invalidate and
revalidate the data. Query methods do not mutate the shared resource; at most two
dataset resources are retained. Names are read locally on rerun. The app binds
to loopback and makes no runtime Riot/CDN requests. UI tests cover support/kind/base
filters, conditional detail/comparison, empty groups, localization state, and cache
invalidation; they use explicitly invented fixtures, not the real study sample.

## 3. DS&A decision, alternative, and complexity

**Implemented choice:** a dictionary mapping namespaced feature keys such as
`('trait', source_id)` and `('item', source_id)` to sets of observation IDs.
Intersect postings starting with the smallest set. Keep observations separately
and calculate statistics over the selected IDs. Namespacing prevents an item ID
from being confused with a trait ID. `ParticipantRecord` already represents a
board using immutable sets; `InvertedIndex`, `PlacementSummary`, `FeatureResult`,
and `CohortComparison` represent the index and statistics separately.

**Straightforward alternative:** for every query, scan all scoped records and
check their feature sets. This independent implementation is the correctness
reference as well as a timing baseline. Both approaches should return the same
records and statistics; the intended advantage is repeated-query performance.
`baseline.py` shares domain types/argument validation, but no index, indexed
aggregation helper, or ranking-sort helper.

Let N be record count, F total distinct feature occurrences across records,
r query predicates, s the smallest posting size, m matched records, and K distinct
features in a selected cohort. Hash operations have expected constant cost.

| Operation | Scan baseline | Inverted index |
| --- | --- | --- |
| Extra index build | None | O(N + F) time and space |
| Single-feature query plus statistics | O(N) | O(s) after expected O(1) dictionary lookup |
| r-feature AND query plus statistics | O(Nr) | O(r log r + rs + m), including posting-size sorting and starting with the smallest posting |
| No-filter summary | O(N) | O(N); no general speedup is promised |
| Complete ranking in a cohort | O(records + feature occurrences + K log K) | Same aggregation/sorting order once the cohort is selected |

On small data, one-shot CLI use, or common features, the index may not pay for
itself. `python -m tft_explorer benchmark` writes private evidence to
`output/analysis/benchmark.json`: separate median index/scan build times,
selection-only and selection-plus-statistics timings, peak index-allocation memory,
and estimated queries needed to amortize extra construction. The same deterministic
rare/common singles, real co-occurrences, unknown/all queries are used across
quarter/half/full prefixes of the verified snapshot. Five warm repeats are the
default; timing order alternates and results are not cached. Snapshot parsing and
query construction are excluded from timing. Memory tracing runs separately.
Every query's IDs/statistics must agree before timing begins. The artifact records
Python/platform and the records SHA-256; it is supplied privately with course
evidence or regenerated using the command. Hardware and query mix affect timings;
no universal speedup or faster complete-ranking sort is promised. Generated stress
data, if ever used, must be labeled and excluded from substantive TFT results.

## 4. Falsification line and evaluation plan

**If the index and an independent full scan disagree on selected observation IDs,
sample counts, top-four counts, placement sums, or deterministic ranking order for
the same accepted data and filters, the system violates its analysis contract.**

`tests/test_analysis.py::test_falsification_contract_for_and_filters` is a focused
check: a hand-calculated trait AND item query must select exactly the expected
boards, with matching index/scan summaries. The surrounding suite checks all
hand-feature pairs, namespaces, ties, unrounded sorting, empty denominators,
support thresholds, and filtered presence denominators. A mutation test confirms
the eval rejects an index that ignores filters. Collection/snapshot tests also
cover repeated equipment, inactive traits, missing boards, duplicates, scope
boundaries, integrity, bounded retries, and offline replay.

`python -m tft_explorer verify-analysis` additionally checks every observed feature
against the frozen integer totals; selected multi-feature queries, ranks under all
supported orders, and within-cohort comparisons of every observed trait and item
in the selected contexts are checked against the independent
scan. The private JSON records check counts, input SHA-256, and a deterministic
default-ranking fingerprint. The suite is finite and does not claim to exhaust
every possible filter combination. Both implementations still depend on the same
source data contract; manual parser and statistical tests address shared mistakes.

AI assistance is summarized in `AI_LOG.md`; using assistance does not replace
understanding and explaining the implementation.
