# M001 V2.5 — Mutation Report

**Mission:** M001-TEAM-015  
**Evidence:** `tests/mutation/canary_v25.py`, `tests/mutation/mutation_harness_v25.py`, `tests/results/mutation_results.json`

| Metric | Value |
|---|---|
| Baseline canary | 4/4 PASS |
| Introduced mutations | 2 |
| Detected | **2** |
| Survived | **0** |
| Excluded | 0 |

| Mutation | Controlled defect | Detected |
|---|---|---|
| M1_duplicate_content_detection_removed | disable `E-SOURCE-CONTENT-DUPLICATE` guard | YES (canary C01 fails) |
| M2_source_attribution_removed | remove `check_source_attribution()` call | YES (canary C02 fails) |

Exact output: `BASELINE_EXIT 0`, `DETECTED 2/2`. Mutation testing used disposable copies only; no preserved workspace was mutated. Canary C03 verifies legitimate derived reuse still passes, so the mutations cannot be masked by over-blocking.
