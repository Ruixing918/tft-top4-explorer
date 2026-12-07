# Public display-name catalog

`features.json` contains the complete public trait/item name lists from Riot Data
Dragon release `16.23.1`, in English and Simplified Chinese. It contains no match
records, player identifiers, usage counts, or statistics derived from the study
sample. All entries from the four public endpoints are retained, not just names
observed in the local snapshot. Source URLs, release, assembly time, and semantic
payload hashes are stored in the file.

The catalog is used only to label exact source IDs. It never changes or merges
analysis records. Trait IDs matching `DA_<name>19_UniqueTrait` display `<name>`
in both languages (for example, `DA_Teemo19_UniqueTrait` becomes `Teemo`), taking
precedence over the catalog's localized name. This removes only the exact prefix
and suffix; source IDs and counts stay unchanged. Search still accepts the
original ID and catalog names. Other unknown IDs fall back to the ID itself; duplicate human-readable
names are qualified with IDs. The release used for labels is not evidence of a
match's exact balance patch. The app reads this file locally and does not fetch
assets, labels, or match data at runtime.

Optional refresh (network needed, no Riot key):

```powershell
python scripts/fetch_catalog.py --release 16.23.1
```

Reference: <https://developer.riotgames.com/docs/tft#data-dragon>.
