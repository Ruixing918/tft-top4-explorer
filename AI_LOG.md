# AI assistance log

Concise entries summarize the principal assistance and design decisions.

## 2026-12-07 — Requirements and initial data-access implementation

- Asked Codex to interpret the course requirements, evaluate a TFT traits/items
  top-four explorer, and start with small, reviewable steps.
- Kept the bounded, post-game analysis scope and the planned inverted-index versus
  full-scan comparison. Started with a small collector and offline quality checks
  before implementing rankings.
- Limited the initial platforms to NA/EUW and kept credentials/raw responses local.
  Corrected a local key mismatch and added an explicit project User-Agent after
  HTTP 403 responses. Verified live data access and kept real responses local.
  Precise patch filtering remains unsupported when the reported version is unknown.
- Used Codex to draft the statistical contract and the combined proposal/check-in.
  Kept per-board item deduplication, an explicit NA/Set 19/time-window scope, and
  honest separation of completed work from planned rankings and interface work.
  Kept an identifier-free real specimen locally. The public repository instead
  supplies fetching code and a labeled synthetic demo. The check-in PDF and real
  progress output remain local for direct course submission.
- Added batch collection and offline snapshot verification with Codex. Kept
  explicit cohort filters, per-match deduplication, resumable queues, and a scan
  of integer feature totals for reproducibility; real payloads remain local.
  Verified the private snapshot in a fresh clone with credentials absent and
  network connections disabled. Rankings and the interface remain future work.
- Implemented indexed analysis with Codex and kept a separate scan reference.
  Retained exact-rate sorting, hand-calculated edge cases, a broken-index check,
  and separate construction/warm-query measurements. The interface is next.
- Built the bilingual Streamlit views with Codex and checked real-data navigation.
  Kept labels separate from IDs, cached the verified index, and fixed language
  switching so the selected dataset and filters do not reset.
