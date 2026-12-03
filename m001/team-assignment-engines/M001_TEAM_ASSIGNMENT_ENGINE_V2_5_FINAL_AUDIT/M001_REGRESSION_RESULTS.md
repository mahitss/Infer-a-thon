# M001 V2.5 — Regression Results

**Mission:** M001-TEAM-016  
**Evidence:** `tests/results/regression_results.json`, `reports/REGRESSION_AGENT_NOTES.md`

| Execution | Exit | Cases | Passed | Failed / defect | Inconclusive |
|---|---|---|---|---|---|
| V2.5 regression discover | 0 | 129 | 129 | 0 | 0 |
| Original adversarial discover | 0 | 24 | 24 | 0 | 0 |
| NEW-D05-01 focused `test_v25_clone.py` | 0 | 19 | 19 | 0 | 0 |
| Independent 50-case corpus | 0 | 50 | 47 | 3 (COMB-03, COMB-12, ST-02) | 0 |
| Refined cases | 0 | 14 | 10 | 2 (expectation mappings) | 2 |
| Independent mutation harness | 0 | 2 introduced | 2 detected | 0 survived | 0 excluded |
| CLI cases | 1/0/1/2/2/2/2 | 7 | 7 exit-matched | 0 | 0 |
| Determinism (two cwds) | 1 | 1 | identical stdout/stderr | 0 | 0 |
| Preservation | 0 | 2 | baseline match | 0 | 0 |

The three corpus defects are unchanged expectation/fixture artifacts. The refined harness originally had no verdict oracle; the auditor established deterministic oracles mapping 10 cases to known expectations and 2 to known artifacts, leaving 2 inconclusive (DIM-02, ST-02). Inconclusive and artifact cases are not counted as passes. No requested test was skipped; all mutations ran in disposable copies. CLI stderr was empty with no tracebacks; V2.5 tree and state hash matched the audit baseline.
