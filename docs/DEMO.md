# Personal screen recording - target 4 minutes

The supplied final-deliverables instructions require **your screen and your spoken
explanation**, 3-5 minutes, in the order below. Read and understand the relevant
code first. This guide is preparation, not a replacement recording or a claim that
the defense has been completed. No slides are required.

## Before recording

- Import the course-private real snapshot. Install both requirements files.
- Run `python scripts/check_release.py`, then `python -m streamlit run app.py`.
- Use a readable desktop window. English is available in the sidebar; both
  languages show the same observations. Keep credentials and raw responses closed.
- Have SPEC.md, `tests/test_analysis.py`, and the benchmark JSON available locally.
  Select ordinary trait/item examples with nonempty comparison groups beforehand.
- Test your microphone. Use your own voice and explain the decisions in your own
  words. Keep the private snapshot available to the grader.

## 0:00-1:45 - The running system

Introduce the question: which recorded final-board traits/items are associated with
top-four finishes in this bounded ranked sample? Show the scope and sample counts.
Explain that one observation is one player's board and fourth place counts.

1. Rankings: switch trait/item, change support, and explain rate versus sample size.
   Toggle the unique-trait display filter and explain why a spectacular rate need
   not be actionable advice. Cleaning names does not merge source IDs.
2. Details: choose a feature and read its support, average placement and eight-bin
   distribution. Co-occurrences are frequent pairs, not estimated synergies.
3. Filters/comparison: set one trait condition and compare an item inside that
   cohort. State both group sizes and describe the gap in percentage points. Every
   selected predicate is AND on the same board. Clear base filters if necessary.

## 1:45-2:40 - DS&A decision

Show the SPEC complexity table and a short part of `InvertedIndex.select`.
Explain dictionary -> namespaced feature -> set of board IDs, smallest-first set
intersection, versus the independent full scan. Show the measured sizes in your
local benchmark and read one measured comparison. Include index construction:
repeated queries can repay it, while one query on small data may favor scanning.
Do not claim faster sorting or a universal speedup.

## 2:40-3:30 - Falsification and actual test run

Read the exact bold falsification sentence in SPEC.md. Show
`test_falsification_contract_for_and_filters` and explain its hand-calculated
expected boards. Run, on screen:

```powershell
python -m pytest tests/test_analysis.py::test_falsification_contract_for_and_filters -q
```

Explain what OR-instead-of-AND or ignoring a filter would do to the selected IDs.
If time allows, mention the separate mutation checks in `test_evaluation.py`.

## 3:30-4:10 - One limitation

Choose one and make its consequence concrete: convenience sampling, unknown exact
patch, correlated boards/repeated players, or final-board game-state confounding.
For example, a unique trait appearing on winning boards is not evidence that
forcing it earlier causes wins. The system describes this sample; it does not
forecast a new match. Stop before five minutes.

## Hand-in

Upload the repository link and your video file or accessible video link on Canvas.
Supply the real snapshot and checksum through a permitted course-private file/link
route so the grader can reproduce this exact sample without renewing a Riot key.
The combined check-in is a separate PDF submission. Verify both submissions and
the grader's access; a local Windows path is not a shareable data/video link.
