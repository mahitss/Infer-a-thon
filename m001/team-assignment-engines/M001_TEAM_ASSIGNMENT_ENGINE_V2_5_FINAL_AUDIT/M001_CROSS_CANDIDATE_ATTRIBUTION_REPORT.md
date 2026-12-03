# M001 V2.5 — Cross-Candidate Attribution Report

**Mission:** M001-TEAM-016

## Verified outcome

Same content attributed to Candidate A and Candidate B, different subjects, appointments or roles, and a cloned evidence id with a new source identifier are all blocked:

- `E-SOURCE-CONTENT-DUPLICATE` — identical bytes under a second source id
- `E-SOURCE-ATTRIBUTION-MISMATCH` — the same content bound to a different candidate/role context
- `E-EVIDENCE-CLONE` — cloned evidence without explicit `derived_from`

The original V2.4 bypass (Stage B YES, zero issues) is confirmed and no equivalent V2.5 bypass was found.

## Control dependency note

The legacy clone guard still keys on mutable `(source_id, content_hash)`; V2.5 resistance depends on duplicate-content detection plus attribution enforcement working together. In-memory disablement of duplicate detection allows same-candidate duplicate content to pass, but the independent mutation test M1 removes that control and is detected by canary C01. This is a documented single-control dependency, not an unpatched bypass: the combined controls are required and both are verified.

`check_source_attribution` reads `source_id`; the `source_ref` bypass is covered by duplicate detection and was probed without finding an exploit.

## Inconclusive cases (not counted as passes)

Cross-candidate `derived_from` policy ambiguity, revoked parent handling, lowercase-digest fail-closed inconsistency, unrelated parent, and incompatible parent evidence type remain inconclusive or are retained LOW residuals. None was silently closed; none demonstrated a cross-candidate attribution bypass.
