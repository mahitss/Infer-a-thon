# M001 V2.4 — Regression Test Report

**Mission:** M001-TEAM-013  
**Evidence:** `reports/verification_runs.json`, `reports/logs/*.txt`

## Executed commands and exit codes

| Command | Exit | Result |
|---|---|---|
| `python -m unittest discover -s tests/adversarial -p 'test_*.py' -v` | 0 | 24/24 OK |
| `python -m unittest discover -s tests/regression -p 'test_*.py' -v` | 0 | 110/110 OK (83 V2.3 + 27 new V2.4) |
| `python tests/independent/independent_adversarial_v21.py` | 0 | 50 cases: 47 secure / 3 expectation artifacts |
| `python tests/independent/refined_cases_v21.py` | 0 | 14 cases executed (observational, no verdict oracle) |
| CLI current/valid/schema-failure/malformed/UTF-8/dup-key/missing | 1/0/1/2/2/2/2 | empty stderr, no traceback |
| Determinism across two cwds | — | byte-identical stdout/stderr/exit |

## Seven previously open corpus cases

- COMB-03, COMB-12, ST-02 remain expectation/fixture artifacts (set-semantics collapse, misf constructed mutation, no freshness contract). No policy weakened.
- EVID-03, EVID-06, ID-02, ID-07 now emit stable blocking codes (`E-SOURCE-HASH-MISMATCH`, `E-EVIDENCE-TIMESTAMP-MISMATCH`, `E-CANDIDATE-IDENTITY-COLLISION`, `E-COMBINATION-APPROVAL-MISSING`) and are counted secure. Their corpus expectations were updated to the new codes; the fixes strengthen, not weaken, the gates.
- The 14 refined cases remain separately classified as inconclusive/observational; none is counted as passing.

## New V2.4 cases (27)

Six findings covered: source substitution/stale/copied hashes; acquisition/authored/recorded chronology and offset equivalence; NFC/NFD/case/NFKC/zero-width collisions and valid international refs; explicit aliases, conflicts, unverified aliases, split identities; Hangul fillers in all decision-text fields; relabelled clones, explicit derived_from, distinct provenance.

## Adaptations disclosed

Legacy V2.3 tests that constructed evidence inline were updated to register immutable sources and temporal fields. No policy expectation was weakened; adaptations reflect the V2.4 data model.
