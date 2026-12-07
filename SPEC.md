# TFT Top-4 Explorer - system contract

**Status: development specification, December 7, 2026.** Scoped batch collection,
deduplication, bounded participant-history discovery, checkpoints, normalized
final-board records, and offline snapshot export/verification are implemented.
Rankings, inverted indexes, the scan baseline, and Streamlit interactions below
remain the agreed build plan, not claims that those features already work.

## 1. Purpose, inputs, outputs, and limits

Explore associations between recorded final-board traits/items and top-four
finishes in a bounded North American TFT standard-ranked sample. Initial analysis
scope: platform `na1`, queue `1100`, Set `19`, and match timestamps in the UTC window
`2026-12-01T00:00:00Z <= game_datetime < 2026-12-08T00:00:00Z`.
The target is approximately 1,000 unique matches, subject to API availability;
actual collected and accepted counts will be reported. The EUW collector remains
available for access checks but EUW records will not be mixed into the NA analysis.

Inputs: locally cached Riot match JSON. An identifier-free real specimen is kept
locally for inspection; the public repository contains collector code and synthetic
demo/test data, not real participant payloads or real-match progress evidence.
Outputs planned for Streamlit: (1) trait/item rankings, (2) a searchable feature
detail view with placement distribution, and (3) combined filters and cohort
comparisons. At least the third interaction will exercise the inverted index.

This is a historical sample explorer. It does not estimate causal effects,
guarantee a future finish, represent a random sample of the whole server, or
reconstruct mid-game choices. Matches found through selected seed players are a
convenience sample; all eight accepted participants are retained. Observations
from the same match, and repeated appearances by the same player, are dependent.
Discovery is breadth-first, capped at 100 history IDs per player and 10,000
discovered players; each invocation also has configurable API-call/player limits.

## 2. Data contract and statistical definitions

### Sources and provenance

- **Riot Account API:** resolve a complete `gameName#tagLine` to a PUUID for history
  lookup. Account identifiers are used for collection, not shown in analysis.
- **Riot TFT Match API v1:** fetch recent IDs and full match responses through the
  `americas` routing host. Real data, not generated observations, populate results.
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
they are not proof that the match itself was invalid. The batch collector will
report excluded counts and reasons. Unsupported fields are never filled with
invented observations. Unknown feature IDs remain visible as IDs; future friendly
labels must not merge distinct IDs.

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

Combined filters use AND semantics: every chosen trait/item must occur on the
same board. No filters select all records in scope. Unknown IDs yield an empty
cohort. Comparisons must show both sample sizes and the exact filters; they remain
descriptive and do not imply equipment causes the observed difference.

### Snapshot implementation and final real-data reproduction acceptance

`freeze` creates a snapshot from exactly the accepted collection catalog, while
`verify-data` loads it without a live key or network request. Default analysis/UI
loading will use this loader when those features are built. Synthetic fixtures
remain a separate test/demo track and never replace missing analysis data.

The implemented snapshot package contains normalized real records, a schema version,
the scoped match-time window, source/fetch provenance, cleaning/filtering rules,
accepted/excluded counts, and SHA-256 file checksums. Account identifiers and API
keys are excluded. The package will remain outside the public repository and be
provided through a course-private submission channel; access for the grader must
be checked before final hand-in. Public fetching code remains the alternate path
for refreshing data, not the only way to reproduce submitted results.

README instructions specify how to place/extract the snapshot in ignored
`data/local/` and verify it. This stage uses Python's standard library; pinned
Streamlit dependencies and interface startup instructions will be added later.
Integrity and schema checks fail when data is missing or altered. Expected global
counts and per-feature sample/top-four counts and placement sums are frozen in
the private manifest and checked on load. Expected ranking order will be added
when the analysis implementation is built.

Final acceptance: from a fresh clone plus that package, with no `.env` or API key
and no network access during analysis, the grader can load the real data, pass
the correctness checks, and reproduce the documented statistics and rankings.
Timing measurements may vary by hardware and are not expected to match exactly.
The initial one-match local specimen is only an access check. The submitted
snapshot must be made from the completed collection; grader access and final
interface/ranking reproduction remain checks for final hand-in.

## 3. DS&A decision, alternative, and complexity

**Planned choice:** a dictionary mapping namespaced feature keys such as
`('trait', source_id)` and `('item', source_id)` to sets of observation IDs.
Intersect postings starting with the smallest set. Keep observations separately
and calculate statistics over the selected IDs. Namespacing prevents an item ID
from being confused with a trait ID. `ParticipantRecord` already represents a
board using immutable sets; the index and aggregate objects will be separate.

**Straightforward alternative:** for every query, scan all scoped records and
check their feature sets. This independent implementation is the correctness
reference as well as a timing baseline. Both approaches should return the same
records and statistics; the proposed advantage is repeated-query performance.

Let N be record count, F total distinct feature occurrences across records,
r query predicates, s the smallest posting size, m matched records, and K distinct
features in a selected cohort. Hash operations have expected constant cost.

| Operation | Scan baseline | Inverted index |
| --- | --- | --- |
| Extra index build | None | O(N + F) time and space |
| Single-feature query plus statistics | O(N) | O(s) after expected O(1) dictionary lookup |
| r-feature AND query plus statistics | O(Nr) | O(rs + m), assuming set membership/intersection and the smallest posting first |
| No-filter summary | O(N) | O(N); no general speedup is promised |
| Complete ranking in a cohort | O(records + feature occurrences + K log K) | Same aggregation/sorting order once the cohort is selected |

On small data or common features the index may not pay for itself. Benchmarks
will report build cost separately from repeated query cost, verify equal results,
and use several sizes/subsets of the collected real dataset. Any generated stress
data must be explicitly labeled and kept out of substantive TFT results.

## 4. Falsification line and evaluation plan

**If the index and an independent full scan disagree on selected observation IDs,
sample counts, top-four counts, placement sums, or deterministic ranking order for
the same accepted data and filters, the system violates its analysis contract.**

The corresponding index-versus-scan tests are planned, not implemented yet. They
will be complemented by hand-calculated cases so shared preprocessing mistakes
cannot pass unnoticed. Existing tests cover fourth/fifth boundaries, repeated
items, inactive traits, invalid placements, unsupported modes, missing boards,
unsupported item mappings, authentication, bounded retries, and offline replay.
Planned cases include match deduplication, set/time filtering, unknown/empty
queries, AND versus OR mistakes, minimum support, ties, and empty denominators.

AI assistance is summarized in `AI_LOG.md`; using assistance does not replace
understanding and explaining the implementation.
