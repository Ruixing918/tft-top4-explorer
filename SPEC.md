# TFT Top-4 Explorer - implemented contract

## 1. Purpose, inputs, outputs

The player-facing Streamlit application has three navigation entries:

1. Rankings of champions, regular traits, standard completed items, or artifacts.
2. Champion builds using standard equipment, with recommendations and an optional
   equipped-item condition for same-champion equipment pair queries.
3. Artifact carriers: choose an artifact, then rank the champions who held it.

These provide ranking/search, champion-specific recommendations, conditional
equipment-combination queries, and reverse artifact-holder exploration. Forward
queries use champion/item postings; reverse queries use item-only postings.

Inputs are a verified real board snapshot, its verified per-champion loadout
companion, and complete public Riot name/classification metadata. Missing/corrupt
inputs fail explicitly. Synthetic test/demo data never substitutes for real results.
The interface contains a brief game introduction and purpose; provenance, methods,
and limitations are documented here and in README instead of displayed as banners.

The collection default is NA1, standard-ranked queue 1100, Set 19, match timestamps
in UTC `[2026-12-01T00:00:00Z, 2026-12-08T00:00:00Z)`. This is a convenience sample
frozen at collection time, not a census of the completed window or the server.
The collector supports a separate EUW scope, but samples are not combined.

## 2. Data contract and statistical behavior

### Real source and normalization

Authenticated Riot Account API resolves a Riot ID to a collection identifier. TFT
Match API supplies histories/details through regional routes. Raw JSON and account
identifiers stay local. Every accepted match has canonical response hashes and
fetch provenance; collection uses cached details, bounded retries/pacing,
deduplication, resumable checkpoints and bounded participant-history discovery.

| Source field | Required behavior |
| --- | --- |
| `metadata.match_id` | Match identity; one accepted response per ID. Changed cached responses fail verification. |
| `info.queue_id`, `tft_set_number`, `game_datetime` | Validate standard ranked, declared set and half-open UTC time window locally. Timestamp is match time in milliseconds, not fetch time. |
| `info.game_version` | Retain reported string. Placeholders do not prove an exact patch. |
| `participants[].placement` | Exactly eight participants with integer placements 1-8, each once. Booleans are not valid ranks. |
| `traits[].name`, `tier_current` | Active only when integer tier > 0; omitted zero means inactive. Combine active tiers under one exact trait ID. |
| `units[].character_id` | Exact champion identity for equipment ownership. Never assign equipment using board trait names. Missing IDs reject unit enrichment. |
| `units[].itemNames` | Validate nonempty strings; deduplicate within a copy. Numeric-only equipment with no names requires a mapping and is rejected by the board quality gate. |

Missing/empty units or trait lists reject a whole match under the conservative
quality gate. This may exclude legitimate unusual boards and bias the sample;
exclusion counts/reasons are retained. No missing observation is invented.

`ParticipantRecord` represents one player board, identity `(match_id, placement)`.
It stores activated traits and a union of equipped item IDs, each once per board.
`ChampionBoard` represents one champion type on one board, identity
`(match_id, placement, character_id)`. It preserves a tuple of separate immutable
copy loadouts. A requested item combination must be contained in at least one
single loadout; unions across copies or champions are forbidden. Multiple matching
copies still contribute one board to sample counts.

The board snapshot is `manifest.json` plus `records.jsonl`. Enrichment re-reads
only accepted raw responses, verifies original hashes, and writes `units.jsonl`
and `unit_manifest.json`. The unit manifest records the parent board hash, unit
file SHA-256, record count and expected per-champion integer totals. Offline loading
verifies hashes, unique identities, full board coverage, equal per-board equipment
unions, record counts and champion totals. Altered same-size/same-mtime files also
invalidate the Streamlit content cache. A complete private archive has all four
files; it contains no key/account fields. Match IDs remain for provenance.

### Public static metadata and classification

Riot Data Dragon release `16.23.1` supplies full champion/trait/item name catalogs in
`en_US` and `zh_CN`, stored under `data/catalog/` with source URLs and payload hashes.
Name metadata is separate from analysis identity. Both Akali forms retain distinct
IDs and display qualifiers. Champion names are not guessed from trait names.

`classification.json` is a disjoint, exact-ID allowlist: standard completed items,
artifacts, regular traits. It uses the complete public metadata and documented
rules, not observed win rates. Ordinary and artifact IDs cannot overlap.

- Exclude all `UniqueTrait` IDs and Seraphine's Indie/Rising Star/Superstar states.
- Exclude non-combat Mystical Instrument from regular traits. Keep R&B, which has
  two champions, despite its first breakpoint being one.
- Ordinary items are the explicit 36 craftable combat-item IDs. Artifacts are the
  explicit 32 current `DA_Artifact_`/`DA_Item_Artifact_` entries.
- Exclude emblems, Radiant versions, components, support items, team-size items,
  consumables and set-specific special rewards from both requested item groups.
- Unclassified future/unknown IDs do not silently become ordinary items.

Full public metadata is preserved; filtering excludes categories from exploration
without rewriting raw source identities. Source links and category exceptions are
in `data/catalog/README.md` and the classification file.

### Counts, ranking, recommendations

For a feature and its qualifying board cohort: sample `n` is unique matching
boards; top-four count is placement <= 4; rate is top-four count / n; average
placement is placement sum / n. Empty means/rates are unavailable. A complete
unfiltered game necessarily contributes four top-four observations out of eight.

Rankings require configurable positive support (default 30). Options are top-four
rate descending, average placement ascending, or support descending. Exact
fractions determine rate/mean order; ties use support descending and exact ID
ascending. Localized names and rounding never affect ordering. Trait/item rankings
use per-board presence; champion rankings use per-champion-board presence.

For a chosen champion, recommend up to five standard completed items by exact
average placement ascending, support descending, ID ascending. Require n >= 10 for
each candidate. An opt-in small-sample switch lowers the floor to 5 and marks rows
with n in 5..9. General leaderboards retain their default support of 30.

With an optional standard item equipped, first select boards where that champion
holds it. Require at least the selected support floor (10, or 5 when opted in).
For each other candidate, require both items on the same copy and the same support
floor for that pair. Exclude the
selected item itself. Sort the resulting pair cohorts by mean rank and return at
most five per category. This ranks pairs against each other; it does not impose an
additional improvement-over-baseline test. Repeated copies/equipment have no extra
weight. All star levels are pooled; final-board items do not reveal when an item
was crafted or whether some equipment was temporarily granted by game effects.

If there is no eligible pair, explicitly show its insufficient-pair message
and switch to a labeled single-item reference for the same champion,
excluding the selected item. Use the same support floor and at most five actual
single-item results. This is not a pair estimate; an empty single-item reference
also stays empty. The optional item remains selected.

Each equipment result carries its actual reference cohort's integer summary.
Without a selected item, reference = every board containing that champion. With
selected A, reference = boards where that champion holds A. Candidate B uses the
same-copy A+B cohort. Top-four change = candidate top-four count / candidate n
minus reference top-four count / reference n. Display percentage points, rounded
only for presentation. The reference includes boards that also contain B; this is
not a present-versus-absent contrast. A single-item fallback resets its reference to
the whole champion cohort, not the unsupported equipped-item condition.

Recommendation order can be mean rank ascending or change descending, with support
descending and exact ID ascending as tie-breakers. Use exact rational arithmetic
for either order. No missing or zero-support reference is assigned a fake rate.
The optional dropdown contains only standard items. Language switches preserve
view, champion, equipped item, support switch and recommendation order.

The separate reference-rate caption is removed. A tooltip on the change column
states the actual champion/equipped-item reference and percentage. This preserves
the interpretation without another player-facing metric or repeated banner.

### Artifact-to-carrier ranking

An item-only index maps an equipment ID to champion-board positions. For a selected
artifact, group those actual holder records by champion ID; multiple copies on one
board still contribute once. A different champion on the same board cannot become
a holder. Recommend at most five known public-catalog champions, with positive
support configurable from 1 (default 3). Rows below 10 are marked small samples.
Do not fall back to unrelated champions when no holder meets the threshold.

Sort by exact mean placement ascending, top-four rate descending, or sample count
descending; ties use support descending and source ID ascending. These tables show
counts/rates/mean rank, without a change column. Their cohort size is unique player
boards holding the artifact, deduplicated across different holder champions. The
unit-item ownership data and frozen dataset are unchanged.

The developer toolbar/menu is hidden using `client.toolbarMode = minimal` and no
custom menu entries. Framework maintenance actions are not project interactions.

### Reproduction and limits

Provide real fetching code publicly and the exact frozen archive privately to the
grader. README gives install, collection/enrichment, archive import, tests and
startup commands. `check_release.py` runs tests and the three interactions with
network/key lookup disabled during analysis. Tests use labeled synthetic fixtures;
the substantive explorer uses only the real snapshot.

Final-board associations do not establish causal equipment benefits, guarantee a
strategy or predict new games. Sampling is not random/rank stratified; same-game
boards and repeated players are dependent. Unknown exact patches can mix balance
changes. API missingness and complete-board exclusions may bias results. These
limitations are documented here, not inserted as repeated player-facing captions.

## 3. DS&A decision, independent alternative, scale

`ChampionEngine` maps `(champion_id, item_id)` to immutable sets of champion-board
positions; `(champion_id, None)` indexes champion presence. Intersect smallest
postings first, then verify multiple required items against individual copy
loadouts. Omitting that last check creates false pairs across duplicate champions.
Records and postings are separate domain objects with unique-identity invariants.

`ScanChampionEngine` is the independent alternative. It scans all champion-board
records and tests requested items against each copy. It shares result/domain types
but no indexed selection, aggregation or recommendation ordering helper. Hand-
calculated tests cover mistakes both implementations could otherwise share.

Reverse artifact queries use `item_postings[item]`, aggregate actual holder
observations and sort K eligible champions. With H matching holder observations,
their expected cost is O(H + K log K), compared with O(U c + K log K) for the
independent scan. Item-only postings add O(F) storage/build work within O(U + F).

Let U be champion-board records, F item-presence occurrences, r required items,
s the smallest posting, c the maximum copies of one champion on a board, m matched
records, and K candidate items. Expected hash-operation costs apply.

| Operation | Full scan | Champion/item index |
| --- | --- | --- |
| Build | O(U) for an iterable; O(1) when reusing an existing tuple | O(U + F) time/space |
| Query plus summary | O(U c r), with a constant check for no item | O(r log r + r s + s c r + m); same-copy verification needed for r > 1 |
| Recommend K candidates | K repeated scan/summary operations plus O(K log K) sorting | K indexed query/summary operations plus O(K log K) sorting |
| All-champion ranking | Scan per champion | Champion postings plus per-group summary and ranking sort |

The original `AnalysisEngine`/`ScanEngine` also compare board-level traits/items.
Index construction is O(N + board feature occurrences); complete feature ranking
still aggregates selected boards and sorts features. No faster ranking-sort claim
is made. Namespaces prevent equal trait/item text from colliding.

`scripts/evaluate_builds.py` writes private verification and benchmark JSON. It
checks every champion with a finite mix of absent/all, rare/common singles and
actual same-copy pairs; recommendation ordering and reference summaries under both
support floors and both orders are checked for up to 12 spread champions. It
measures the same deterministic query batch at quarter/half/full
complete-match prefixes. Median warm batches, separate construction cost, no result
cache; parsing is outside timing. Timing depends on hardware and mix. The scan
still works at this scale; one isolated query can favor the simpler scan after
construction is counted. The UI reuses the verified index across interactions.

## 4. Falsification line and evaluation

**If indexed and independent full-scan queries disagree on selected observation
IDs, sample counts, placement sums, top-four counts, or deterministic ranking and
equipment recommendation order for the same accepted data and conditions, the
system violates its analysis contract.**

`test_falsification_contract_for_and_filters` checks hand-calculated AND behavior.
`test_champion_and_item_filters_do_not_mix_other_champions_or_copies` checks that
actual same-copy ownership is required. An incorrect OR, board-level equipment
union, cross-copy union, or duplicate weighting fails explicit expected results.
Mutation tests verify the eval rejects ignoring filters, swapped item comparison
groups and merged-copy equipment. Tests also cover exact sorting, support, empty
results, classification, corrupted/foreign snapshots, offline behavior, bilingual
state and cache invalidation. Real-data eval is finite and cannot exhaust every
combination. The student records the required personal explanation; AI assistance
and the user's scope corrections are recorded concisely in AI_LOG.md.
