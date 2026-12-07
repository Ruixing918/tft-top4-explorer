# TFT Top-4 Explorer

SI507 capstone. Explore associations between final-board
traits/items and top-four finishes in a bounded international TFT ranked sample.
The current implementation supports scoped collection, verified offline snapshots,
trait/item rankings, feature details, AND-filter queries, cohort comparisons, and
an inverted index checked against an independent scan, and a bilingual Streamlit
interface. See [the contract](SPEC.md), [design and rubric evidence](docs/DESIGN.md),
and [recording guide](docs/DEMO.md). The student's narrated video and course upload
are separate hand-in steps.

A live API access check has succeeded. Real match responses and the coursework
progress evidence remain local; this public repository publishes fetching code
and explicitly synthetic demonstrations/tests. Reported patch fields may be
unusable, so the planned analysis does not promise exact-patch attribution.

## Small-step roadmap

1. **Done:** resolve one Riot ID, collect a raw match response, and check
   whether placements, traits, and items support the planned analysis.
2. **Done:** freeze the data contract using the real response; prepare the combined
   proposal/check-in PDF and a repository with genuine progress evidence.
3. **Done:** collect a bounded, deduplicated sample for one platform, set, and
   explicit match-time window; record exclusions and create a private snapshot.
4. **Done:** implement normalized domain records, inverted indexes, aggregate rankings,
   and an independent full-scan baseline. Compare correctness and performance.
5. **Done:** build Streamlit ranking, detail, and combined-filter interactions.
6. **Done:** finalize the contract and concise AI_LOG; add a complete offline release
   check and recording guide. See [release iterations](RELEASE_NOTES.md).
7. **Student hand-in:** record your own 3-5 minute explanation and submit the
   repository/video, supplying the real snapshot through a course-private channel.

## Start the Streamlit interface

Python 3.13.5 is the tested interface environment (CLI commands need Python 3.11
or newer). From the repository root, install the pinned interface and test dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
```

Extract the course-private real-data package into `data/local/snapshot/`, then:

```powershell
python -m tft_explorer verify-data
python -m streamlit run app.py
```

Open <http://127.0.0.1:8501>. The server binds to the local computer; it is not a
public deployment. The interface loads the verified real snapshot and bundled
name catalog locally, without a Riot key, remote images, or runtime API requests.
Missing/corrupt data shows import/recovery instructions rather than generated
observations. CLI commands remain standard-library only; the interface needs
Streamlit/pandas/Altair.

Three sidebar modes are available:

1. **Rankings:** choose traits/items, order by rate/mean/presence/support, set
   minimum support, search names/IDs, and export JSON. An optional display filter
   hides trait IDs ending `_UniqueTrait` without changing the base cohort.
2. **Feature details:** inspect one feature's counts and placement distribution,
   then see frequent co-occurrences from the other dimension.
3. **Filters & comparison:** add AND constraints and compare feature-present and
   feature-absent groups within one base. Empty groups have no rate difference;
   differences are descriptive rather than causal.

Base sample filters apply to all modes. English/Simplified Chinese switching
preserves the active page, dataset folder, and filters. The complete public name
catalog is bundled under `data/catalog/`. Trait labels remove the exact
`DA_` / `19_UniqueTrait` wrapper: `DA_Teemo19_UniqueTrait` displays as `Teemo`
in both languages. Original IDs still drive statistics, filters, and exports.
Other unknown IDs remain IDs and duplicate
names are qualified. The display release does not identify the matches' exact
patch. See `data/catalog/README.md` for sources and optional refresh commands.
Active base conditions are shown beside the results. **Clear base filters** resets
these conditions without changing the page or comparison controls. Ranking captions
distinguish eligible features from the requested top-k display; downloads retain
source IDs plus the cleaned/localized display name and display settings.

`st.cache_resource` reuses a verified dataset and immutable index across
interactions. Its key hashes actual file contents, including same-size/same-mtime
changes; two dataset resources are retained at most. `TFT_SNAPSHOT_DIR` can set an
alternative initial folder, and `TFT_UI_LANG=en` can set the initial language.
The sidebar's **Data & sources** panel also accepts a data folder. Result downloads
are local real-data outputs; keep them outside this public repository.

## Run an offline demonstration without a key

The public repository includes an explicitly **synthetic** demonstration:

```powershell
python -m tft_explorer inspect data/demo/synthetic_ranked_match.json
```

This verifies that inspection runs offline; it is not evidence of real API access
and is never part of the real analysis dataset. Actual collection evidence is
prepared separately for the course submission rather than published here.
Real raw responses and the identifier-free real specimen stay local. The public
repository supplies fetching code instead of publishing participant payloads.
See `SPEC.md` for the planned statistics, scope, and algorithm comparison.
The proposal/check-in PDF is prepared separately for Canvas. Document-authoring
files are kept local and are not needed to run the collector or inspect a demo.

## Explore a real snapshot offline

After importing the course-private snapshot, no API key or network is needed:

```powershell
python -m tft_explorer rank --kind trait --top 10
python -m tft_explorer rank --kind item --min-samples 100 --order-by average_placement --top 10
python -m tft_explorer features --kind trait
python -m tft_explorer features --kind item --contains Emblem
```

The default ranking needs at least 30 observations per feature. Top-four rate is
sorted descending, then support descending and source ID ascending. Average
placement is sorted ascending; presence/sample count descending. Comparisons use
unrounded fractions; only presentation should round numbers. All recorded equipped
item types are included, and different source IDs are not merged. CLI output keeps
source IDs; Streamlit adds localized display names.

Use exact IDs from `features` or `rank` in the following examples:

```powershell
python -m tft_explorer detail --kind trait --id EXACT_TRAIT_ID
python -m tft_explorer query --trait EXACT_TRAIT_ID --item EXACT_ITEM_ID
python -m tft_explorer compare --kind item --id EXACT_ITEM_ID --trait EXACT_TRAIT_ID
```

Repeat `--trait`/`--item` to require additional features on the same board (AND).
`detail` and `rank` also accept these filters to define a base cohort. `compare`
partitions one base cohort into feature-present and feature-absent records and
shows both sample sizes. Small cohorts remain visible in details; the minimum
support is a ranking display rule. Empty denominators are `null`, not zero.
These are final-board associations, not causal benefits or opening-play advice.

Add `--output output/analysis/NAME.json` to save any result locally. Real results
stay outside the public repository. The three exploration modes are ranking,
feature detail/search, and combined-query/comparison.

## Analysis verification and performance evidence

```powershell
python -m pytest -q
python -m pytest tests/test_analysis.py::test_falsification_contract_for_and_filters -q
python -m tft_explorer verify-analysis
python -m tft_explorer benchmark
python scripts/check_release.py
```

`verify-analysis` checks observation IDs, histograms, integer feature references,
ranking order, and cohort comparisons against an independent scan. Its query
suite covers every observed feature plus selected co-occurrences, unknown IDs,
and the unfiltered cohort. It is finite, not exhaustive. Hand-calculated tests
also catch OR-instead-of-AND, ID namespace collisions, duplicate observations,
small-support leaders, rounded sorting, and wrong denominators. A mutation test
confirms the eval rejects an implementation that ignores filters.

`benchmark` checks correctness first, then measures median repeated queries at
quarter/half/full snapshot sizes with the same deterministic query mix (rare and
common singles, observed combinations, unknown/all). Index/scan construction,
selection-only timing, selection-plus-statistics timing, and extra index memory
are reported separately. Results are not cached. Snapshot parsing and query-suite
construction are outside the timed region; index-build timings exclude memory
instrumentation. Build cost is amortized only across repeated queries, so one-shot
CLI use can be slower than scanning. Full-ranking sorting is not claimed to speed
up. Timings vary with hardware and query mix; tests impose no speed threshold.

Private evidence is written to `output/analysis/verify-analysis.json` and
`output/analysis/benchmark.json`, tagged with the input records' SHA-256. Override
`--output`, `--sizes`, or `--repeats` when needed. Streamlit reuses the index across
interactions rather than rebuilding it for each query.

`scripts/check_release.py` runs pytest, checks the real snapshot against the scan,
and opens all three views with Streamlit's AppTest. Network connections and API-key
lookup are disabled during its analysis/UI checks. Its private report is
`output/release/check.json`. This complements a manual browser inspection; it does
not claim to replace a visual review. Run it in a fresh clone after importing the
private snapshot. Installation initially needs network access; subsequent analysis
does not. Use `--snapshot PATH` for another snapshot directory.

## Real-data snapshots: offline reproduction

The final real-data package is supplied separately through a course-private
channel. It contains `manifest.json` and `records.jsonl`, not an API key or account
identifiers. It retains match IDs for observation identity and provenance, so it
must not be uploaded to this public repository. Give the grader the private archive
and its checksum alongside the repository/video, using the permitted Canvas file
area or a course-private link. Do not submit only a path on your own computer.
The public synthetic demo is a separate track.

From a fresh clone, place/extract that package into `data/local/snapshot/`:

```powershell
Expand-Archive -LiteralPath PATH_TO_PRIVATE_SNAPSHOT.zip -DestinationPath data/local/snapshot
python -m tft_explorer verify-data --snapshot data/local/snapshot
```

Replace `PATH_TO_PRIVATE_SNAPSHOT.zip` with the actual archive path (quote paths
containing spaces). This command needs only Python, no `.env` or API key. It checks
SHA-256, schema, cohort boundaries, unique observations, complete matches, global
counts, and integer feature totals. Missing or modified data fails explicitly;
the loader never downloads data or substitutes the synthetic demo. Ranking and
query commands above use the same verified offline loader.

## Batch collection and resumption

After configuring a key, start a bounded collection:

```powershell
python -m tft_explorer batch --platform na1 --riot-id "PlayerName#Tag" --target 1000
```

The default cohort is NA standard-ranked queue 1100, Set 19, with match timestamps
in `[2026-12-01T00:00:00Z, 2026-12-08T00:00:00Z)`. It is a convenience sample:
start with one player, then expand breadth-first through participants of accepted
matches. Each player's history is capped at 100 IDs (50 per page); discovery is
capped at 10,000 players. All accepted matches retain all eight boards. This is
not random or rank-stratified sampling. Unknown patch strings remain unknown.

Default limits per invocation: 1,500 logical API calls and 300 queried players.
Retries count separately as HTTP attempts. Configure `--request-budget` and
`--max-players` when needed. Local scope checks apply even if the server returns
out-of-window results. Wrong mode/set/platform, bad timestamps, missing boards,
and unavailable matches have recorded exclusion reasons. Duplicate history IDs
do not cause another download or another denominator contribution.

State is written atomically after each processed response under
`data/local/collection/`; the aggregate report is `report.json`. After an
interruption or a key refresh, resume with:

```powershell
python -m tft_explorer batch --target 1000
```

Scope or raw-directory changes require a different state directory. Changed or
missing previously processed raw responses cause an integrity error. Run only
one collector at a time against the same state directory. Already cached details
are reused, and unfinished requests remain queued after authentication failures.

Freeze exactly the accepted catalog and create a course-private archive:

```powershell
python -m tft_explorer freeze --output data/local/snapshot --archive output/data/tft_real_snapshot.zip
python -m tft_explorer verify-data --snapshot data/local/snapshot
```

`freeze`, `verify-data`, and `package` do not use a key or the network. Freezing
does not overwrite an existing nonempty snapshot directory. To package an
already frozen snapshot later, use a new archive filename:

```powershell
python -m tft_explorer package --snapshot data/local/snapshot --output output/data/tft_real_snapshot.zip
```

The archive has a companion `.sha256` checksum file. Keep both private. Snapshot
checksums detect accidental changes; they do not authenticate an untrusted sender.

## API credentials

Use Python 3.11 or newer. Run all commands from this repository's root folder.
The collector uses only Python's standard library; it has no runtime packages
to install. No API key is required for the offline tests or the inspect command.

Log into https://developer.riotgames.com/ with a Riot account to obtain a
development API key. Development keys expire every 24 hours.

If `.env` does not exist, create it in PowerShell:

```powershell
Copy-Item .env.example .env
```

In a local editor, put the key after `RIOT_API_KEY=` in `.env` and save. Alternatively,
set the `RIOT_API_KEY` environment variable, which takes precedence over `.env`.
Do not paste your key into chat or commit it. `.gitignore` excludes `.env` and raw
responses and real specimens. Raw responses may contain account identifiers; the printed summary
and normalized records omit them.

## Collect one real match

Replace `PlayerName#NA1` with a real player's full Riot ID:

```powershell
python -m tft_explorer collect --platform na1 --riot-id "PlayerName#NA1" --count 1
```

For EUW, use `--platform euw1` and that player's actual Riot ID. Its tag does not
need to match the platform name. The chosen player needs recent TFT games on the
specified platform. This step fetches the most recent matches, which may include
non-ranked modes; it reports and excludes these from analysis rather than
silently treating them as standard-ranked matches.

Inspect up to ten recent matches when checking completeness:

```powershell
python -m tft_explorer collect --platform na1 --riot-id "PlayerName#NA1" --count 10
```

Raw match JSON and collection-provenance sidecars are saved to `data/raw/`.
Already cached match details are reused; account and history requests still
require a live key. A response is analysis-ready only if it is standard ranked
(`queue_id=1100`), has eight final boards with placements 1-8 exactly once, and
passes the trait/item checks. This initial conservative gate excludes empty
boards and unsupported numeric-only item payloads; it is not proof that Riot
has no missing data. Batch collection records exclusion reasons.
Reported versions are displayed verbatim and are not validated patch labels.

Exit status: `0` means at least one response passed; `2` means the quality gate
rejected all inspected responses; `1` means configuration, network, or file errors.

Inspect a downloaded response without an API key:

```powershell
python -m tft_explorer inspect data/raw/ACTUAL_MATCH_ID.json
```

## Offline verification

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests use explicitly synthetic, hand-checkable inputs and mocked HTTP
responses. They verify code behavior; they do not demonstrate access to real
Riot data. No synthetic observations will be presented as collected matches.

## Official references

- [Riot account endpoints](https://developer.riotgames.com/apis#account-v1)
- [TFT match endpoints](https://developer.riotgames.com/api-details/tft-match-v1)
- [API keys, errors, and rate limiting](https://developer.riotgames.com/docs/portal)
- [TFT data and static assets](https://developer.riotgames.com/docs/tft)
