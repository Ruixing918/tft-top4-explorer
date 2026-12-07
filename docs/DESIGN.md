# Design and evidence map

The source of truth is [SPEC.md](../SPEC.md). This page helps a reviewer locate the
implementation and its checks; it is not a self-awarded grade.

| Concern | Implementation | Discriminating evidence |
| --- | --- | --- |
| Complete ranked final boards | `models.py`, `scope.py` | Invalid placements, missing fields, activation tiers, item deduplication, scope boundaries |
| Authenticated real data | `api.py`, `collection.py` | Mocked auth/rate-limit/retry tests; local real snapshot with source provenance |
| Domain objects | `ParticipantRecord`, `FeatureKey`, `Query`, `PlacementSummary` | Constructor invariants and hand-calculated statistical cases |
| Fast repeated AND queries | `InvertedIndex.select` | Independent `ScanEngine`, exact ID equality, AND falsification test |
| Ranking correctness | `AnalysisEngine.rank` | Unrounded fractional ordering, ties, support thresholds, filtered denominators |
| Meaningful comparison | `AnalysisEngine.compare` | Same-base present/absent partition; swapped-item-groups mutation rejected |
| Offline real reproduction | `snapshot.py`, `scripts/check_release.py` | File hash/schema/scope/global and feature totals; no-network three-view check |
| Usable exploration | `ui.py`, `catalog.py` | Ranking/detail/comparison, bilingual state, empty groups, cache invalidation |

## Pipeline

```mermaid
flowchart LR
  A[Riot Account + TFT Match APIs] --> B[Cached raw responses]
  B --> C[Scope and complete-board validation]
  C --> D[Private normalized snapshot + manifest]
  D --> E[Verified offline loader]
  E --> F[Immutable feature postings]
  E --> G[Independent scan]
  F --> H[Rankings / details / comparisons]
  F --> I[Correctness and timing checks]
  G --> I
  J[Public localized catalog] --> H
```

## DS&A argument

Each board is an immutable set of active traits and an immutable set of equipped
item IDs. A namespaced feature maps to a set of board positions. AND queries
intersect the smallest posting first; records are never duplicated by repeated
equipment. A full scan tests the same predicates on each board.

The index trades construction time and memory for repeated selection speed. A
rare feature can select a small posting immediately. A no-filter summary still
visits every board; full ranking still aggregates and sorts features. One isolated
query on a small dataset may favor the scan once construction is included. The
benchmark separates these costs and does not require a speed threshold to pass.

The dataset is finite and the scan still works at this scale. Do not argue that it
is impossible to scan it. The measured benefit is interactive repeated queries;
the app caches a verified index rather than rebuilding it for every control change.

## Five rubric categories

1. **Source and Structure:** authenticated API collection, pacing/retries,
   deduplication/checkpoints, strict cleaning, modular domain objects.
2. **Contract and Spec:** explicit observation identity, denominators, sorting,
   missing-data behavior, complexity comparison, and a checkable falsification line.
3. **Eval Quality:** hand-checkable fixtures, independent scan, edge cases, mutation
   failures, and offline checks. Passing tests are evidence, not proof of all cases.
4. **Complexity and Scale:** measured prefix sizes, separate construction/query and
   memory costs, finite convenience sample. Avoid overstating the scale tier.
5. **User and Insight:** three Streamlit modes and domain-specific cautions. High
   final-board rates can reflect game state rather than useful causal advice.

An A target requires at least Strong in four categories and Minimum in all five;
the teaching team makes that assessment. No numeric weight per category is stated
in the supplied rubric. The milestones are 5% pre-proposal, 35% combined check-in,
and 60% final repository/video, within a capstone worth 25% of the course grade.
