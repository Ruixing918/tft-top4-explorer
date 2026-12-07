# TFT Top-4 Explorer

SI507 capstone in progress. The goal is to explore associations between final-board
traits/items and top-four finishes in a bounded international TFT ranked sample.
The current implementation supports scoped batch collection, deduplication,
resumption, and verified offline real-data snapshots. A draft `SPEC.md` and the
combined proposal/check-in are prepared. Rankings, the inverted index, the
Streamlit interface, and final submission artifacts are not implemented yet.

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
4. **Next:** implement normalized domain records, inverted indexes, aggregate rankings,
   and an independent full-scan baseline. Compare correctness and performance.
5. Build Streamlit ranking, detail, and combined-filter interactions.
6. Finish SPEC.md, tests, README, and the concise AI_LOG; verify a fresh setup;
   prepare and record the 3-5 minute demonstration.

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

## Real-data snapshots: offline reproduction

The final real-data package is supplied separately through a course-private
channel. It contains `manifest.json` and `records.jsonl`, not an API key or account
identifiers. It retains match IDs for observation identity and provenance, so it
must not be uploaded to this public repository. Access for the grader must be
confirmed before final hand-in. The public synthetic demo is a separate track.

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
interface commands will be added in the following stages.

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
has no missing data. Exclusion handling will be refined after the real-data check.
Reported versions are displayed verbatim and are not yet validated patch labels.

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
