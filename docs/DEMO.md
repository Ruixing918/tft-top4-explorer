# Four-minute personal screen demonstration

Install/import according to README and start `python -m streamlit run app.py`.
Record your screen and your own voice. The guide prepares the defense; it is not
an already completed video. Keep credentials and raw account responses closed.

## 0:00-1:45 - Three interactions

1. Rankings: switch between champion, regular-trait, standard-item and artifact
   categories. Explain sample count, top-four rate and lower-is-better average rank.
2. Champion recommendation: select a champion and show standard completed items.
   Items are actually on that champion, not merely on its team.
3. Equipped-item query: choose one standard item already held. Show how the best
   same-copy item combinations change. Read one percentage-point change against
   the reference explained in the change-column tooltip. Switch mean/change order and the small-sample
   option. Insufficient pairs are labeled and fall back to single-item references;
   explain that those rows do not describe the selected pair.

4. Artifact carriers: choose an artifact, show the actual holder rankings and its
   adjustable sample minimum. The former per-champion artifact tab is removed.

These interactions are within three navigation entries. Explain that multiple
copies of one champion count once per board; separate copies do not create pairs.

## 1:45-2:40 - DS&A comparison

Show `ChampionEngine.select` and the SPEC complexity table. Explain champion/item
postings, smallest-first intersection and the final same-copy check. Contrast the
independent full scan. Read one measurement from the locally regenerated
`output/analysis/champion-builds.json`, including construction cost. Describe why
repeated selective queries can repay construction while one small query may not.

## 2:40-3:30 - Falsification and test

Read the exact bold sentence from SPEC.md. Show and run:

```powershell
python -m pytest tests/test_builds.py::test_champion_and_item_filters_do_not_mix_other_champions_or_copies -q
```

The invented fixture includes two copies of champion A with X and Y separately,
and another champion holding both. Neither may count as A holding X and Y together.
Explain which expected IDs catch those plausible errors. Test data is synthetic;
the actual application dataset is real.

## 3:30-4:10 - One limitation

Explain one concrete limitation from SPEC in your own words. For example,
final-board item associations do not estimate what crafting that item earlier
causes; star level, game state and repeated-player dependence are not controlled.
The insufficient-data rule is a recommendation cutoff, not proof that an item is
weak. Do not claim that a finite test suite checks every possible combination.

Stop before five minutes. Replay to check audio/readability. Submit the repository
link and your video on Canvas, providing the complete private four-file snapshot
and checksum through a permitted course-private route for grading.
