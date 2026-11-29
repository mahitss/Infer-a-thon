# M001 V2.5 — Regression Report

**Mission:** M001-TEAM-015  
**Evidence:** `reports/verification_runs.json`, `reports/logs/*.txt`

| Command | Exit | Result |
|---|---|---|
| `python -m unittest discover -s tests/adversarial -p 'test_*.py' -v` | 0 | 24/24 OK |
| `python -m unittest discover -s tests/regression -p 'test_*.py' -v` | 0 | 129/129 OK (110 V2.4 + 19 new) |
| `python tests/independent/independent_adversarial_v21.py` | 0 | 50 cases: 47 secure / 3 expectation artifacts |
| `python tests/independent/refined_cases_v21.py` | 0 | 14 cases, unchanged inconclusive/observational classification |
| CLI current / valid / schema-failure / malformed / UTF-8 / dup-key / missing | 1/0/1/2/2/2/2 | empty stderr, no traceback |
| Determinism across two cwds | — | byte-identical stdout/stderr/exit |

The three corpus artifacts (COMB-03, COMB-12, ST-02) retain their prior classifications and are not counted as passes. The 14 refined cases remain inconclusive because the harness emits observations without a deterministic verdict oracle. No test was skipped; case 14 of the new group is explicitly not-applicable (no concurrency support) and is not counted as passing.

Manifest verification: 0 hash mismatches. Preservation: all prior workspaces and HEAD `5e8c477…` unchanged with a clean tree.
