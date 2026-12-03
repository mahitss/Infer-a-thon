# M001 V2.5 — Residual Finding Status

**Mission:** M001-TEAM-015

## Remediated

NEW-D05-01 (MEDIUM) — independently reproduced against V2.4, corrected in V2.5 by content-digest identity, duplicate-content detection and source-attribution enforcement; 19 new tests and 2 detected mutations.

## Unchanged and still open

| Finding | Severity | Status |
|---|---|---|
| NEW-D05-02 | LOW | OPEN — cyclic/self-referential `derived_from` partially addressed (cycles now blocked; parent type/source consistency not fully enforced) |
| NEW-ID07-01 | LOW | OPEN — combination-review evidence subject not alias-resolved |
| NEW-EVID03-01 | LOW | OPEN — surrogate source content now yields `E-SOURCE-CONTENT` instead of an exception; retained for independent confirmation |
| NEW-EVID03-02 | LOW | OPEN — contradictory `source_ref`/`source_id` precedence |
| NEW-EVID06-01 | LOW | OPEN — string-vs-instant equality for `timestamp`/`acquired_at` |
| N-10 | MEDIUM | UNDECIDED Product Owner decision — evidence freshness windows |
| N-13 | MEDIUM | UNDECIDED Product Owner decision — confusable-character identity policy |
| N-14 | MEDIUM | UNDECIDED Product Owner decision — revocation/history semantics |
| COMB-03 / COMB-12 / ST-02 | MEDIUM | expectation/fixture artifacts, unchanged classification |
| 14 refined cases | — | remain inconclusive/observational |

No severity was downgraded and no unrelated finding was closed because this remediation passed. The traceability update is limited to NEW-D05-01.
