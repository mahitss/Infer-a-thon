# M001 V2.5 — Mutation Results

**Mission:** M001-TEAM-016  
**Evidence:** `tests/results/regression_results.json` (mutation_testing block)

| Metric | Value |
|---|---|
| Introduced | 2 |
| Detected | **2** |
| Survived | **0** |
| Excluded | 0 |

- **M1 — content-duplicate detection removed:** patch disables the `prior_sid` duplicate guard. Independent oracle `v25_same_bytes_new_source_same_candidate.json` no longer emits `E-SOURCE-CONTENT-DUPLICATE` and becomes Stage B ready → DETECTED.
- **M2 — source attribution enforcement removed:** patch removes the `check_source_attribution()` call. Cross-candidate fixture no longer emits `E-SOURCE-ATTRIBUTION-MISMATCH` → DETECTED.

Both mutants were applied only to disposable copies. The canary also verifies that legitimate derived reuse still passes, so over-blocking cannot mask the mutations. No mutation survived and no exclusion was needed.
