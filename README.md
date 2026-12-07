# TFT Top-4 Explorer

SI507 capstone in progress. The goal is to explore associations between final-board
traits/items and top-four finishes in a bounded international TFT ranked sample.
The current implementation collects and inspects real data. A draft `SPEC.md`
and the combined proposal/check-in are now prepared. Rankings,
the inverted index, the Streamlit interface, and final submission artifacts are
not implemented yet.

A live API access check has succeeded. Real match responses and the coursework
progress evidence remain local; this public repository publishes fetching code
and explicitly synthetic demonstrations/tests. Reported patch fields may be
unusable, so the planned analysis does not promise exact-patch attribution.

## Small-step roadmap

1. **Done:** resolve one Riot ID, collect a raw match response, and check
   whether placements, traits, and items support the planned analysis.
2. **Current:** freeze the data contract using the real response; prepare the combined
   proposal/check-in PDF and a repository with genuine progress evidence.
3. Collect a bounded, deduplicated sample for one platform, set, and supported
   version/time window. Record exclusions and collection provenance.
4. Implement normalized domain records, inverted indexes, aggregate rankings,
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

## Step 1: credentials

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
