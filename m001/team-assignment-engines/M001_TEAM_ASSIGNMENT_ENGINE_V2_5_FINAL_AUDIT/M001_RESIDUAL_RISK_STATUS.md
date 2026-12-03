# M001 V2.5 — Residual Risk Status

**Mission:** M001-TEAM-016

## Remediated

NEW-D05-01 (MEDIUM) — original V2.4 exploit reproduced; equivalent V2.5 attack blocked with `E-SOURCE-CONTENT-DUPLICATE` and `E-SOURCE-ATTRIBUTION-MISMATCH`; 19 focused tests and 2 detected mutations. No new defect found.

## Preserved without downgrade

- Five LOW residuals: NEW-D05-02, NEW-ID07-01, NEW-EVID03-01, NEW-EVID03-02, NEW-EVID06-01.
- N-10, N-13, N-14 remain **UNDECIDED** Product Owner decisions.
- Three corpus expectation/fixture artifacts: COMB-03, COMB-12, ST-02.
- Refined cases: 10 mapped to known expectations, 2 mapped to known artifacts, 2 remain inconclusive (DIM-02, ST-02).

## Inconclusive identity cases (recorded, not closed)

Cross-candidate `derived_from` policy, revoked parent, lowercase-digest fail-closed inconsistency, unrelated parent and incompatible parent evidence type. These are linked to unresolved policy or retained LOW residuals; none demonstrated a NEW-D05-01 bypass and none was assigned a lower severity.

## Single-control dependency

The legacy clone guard still keys on mutable `(source_id, content_hash)`. V2.5 safety depends on duplicate-content detection and attribution enforcement operating together. Both are individually mutation-tested and detected; the dependency is documented so a future change cannot remove one control without breaking the other.
