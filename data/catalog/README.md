# Public game names and classification

`features.json` retains full Riot Data Dragon trait/item/champion name catalogs in
English and Chinese, with six source URLs, release and payload hashes. It contains
no matches, accounts, counts or real-data statistics. `classification.json` also
contains public IDs only; it is not derived from observed performance.

Sources:

- [Riot static-data documentation](https://developer.riotgames.com/docs/tft#data-dragon)
  and the pinned six JSON source URLs recorded in `features.json`.
- [Riot's Prismatic Tour overview](https://teamfighttactics.leagueoflegends.com/en-sg/news/media/tft-set-19-prismatic-tour-overview/)
  identifies solo traits and Seraphine's three progression states. R&B has Mel and
  Rell and remains a regular trait. Mystical Instruments are a special mechanic.
- [Riot patch 19.1](https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-1/)
  distinguishes core items, Radiant items and artifacts.
- [Set 19 support-item guide](https://lolchess.gg/items/set19/guide?hl=en&type=support)
  identifies Chalice, Randuin, Zeke and Zz'Rot as support rather than ordinary
  completed items or artifacts.

The standard-item group is a positive allowlist of 36 craftable combat items.
The artifact group contains 32 exact IDs, including the differently prefixed
`DA_Item_Artifact_TalismanOfAscension`. Ordinary/artifact groups are disjoint.
Emblems, Radiant variants, components, support/team-size items, consumables and
set-specific rewards are excluded. Unknown IDs do not default to ordinary.

Exclude all `_UniqueTrait` IDs and Seraphine's Indie/RisingStar/Superstar traits.
Exclude the non-combat Mystical Instrument category. Exact IDs remain unchanged
in raw data and snapshots; these are exploration allowlists, not identity rewrites.
The full catalog remains available for source-name lookup. The two Akali forms
have distinct IDs and readable display qualifiers.

Rebuild from public sources:

```powershell
python scripts/fetch_catalog.py --release 16.23.1
python scripts/build_classification.py
```

No runtime network requests are made by the app. A future set needs reviewed
classification rules rather than blindly reusing this set's ordinary-item list.
