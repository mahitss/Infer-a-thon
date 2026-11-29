# M001 V2.5 — Cross-Candidate Attribution Tests

**Mission:** M001-TEAM-015  
**Evidence:** `tests/regression/test_v25_clone.py`, `tests/results/reproduction_v24.json`

All fixtures are marked `SYNTHETIC_TEST_DATA`.

| # | Case | Result |
|---|---|---|
| 1 | same bytes, new source id, same candidate | `E-SOURCE-CONTENT-DUPLICATE` |
| 2 | same bytes, new source id, different candidate | `E-SOURCE-CONTENT-DUPLICATE` + `E-SOURCE-ATTRIBUTION-MISMATCH` |
| 3 | same bytes, changed subject | blocked |
| 4 | same bytes, changed appointment | blocked with attribution mismatch |
| 5 | same bytes, changed role | blocked with attribution mismatch |
| 6 | same bytes, modified acquisition metadata | duplicate + `E-SOURCE-REUSE-REQUIRES-REVIEW` |
| 7 | same bytes, modified recording metadata | blocked |
| 8 | same content, different provenance | `E-SOURCE-REUSE-REQUIRES-REVIEW` |
| 9 | legitimate shared-source reference via `derived_from` | passes |
| 10 | unapproved shared-source reference | `E-EVIDENCE-CLONE` + attribution error |
| 11 | stale digest | `E-SOURCE-HASH-INVALID` |
| 12 | incorrect declared digest | `E-SOURCE-HASH-MISMATCH` |
| 13 | modified source bytes | `E-SOURCE-HASH-INVALID` |
| 14 | concurrent duplicate registration | not-applicable (single-threaded validator) |
| 15 | evidence clone with new evidence id | `E-EVIDENCE-CLONE` |
| 16 | derived evidence with unverified parent | `E-EVIDENCE-DERIVED-UNVERIFIED` |
| 17 | missing canonical source | `E-SOURCE-UNKNOWN` |
| 18 | cyclic/invalid source lineage | `E-EVIDENCE-DERIVED-CYCLE` |
| 19 | repeated execution determinism | identical results |

No cross-candidate re-attribution passes merely through a new identifier. Case 14 is explicitly not-applicable and is not counted as passing.
