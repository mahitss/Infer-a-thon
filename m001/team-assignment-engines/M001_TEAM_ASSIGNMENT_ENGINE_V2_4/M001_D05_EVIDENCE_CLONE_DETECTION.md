# M001 V2.4 — D-05 Evidence Clone Detection

**Mission:** M001-TEAM-013  
**Canonical:** D-05 MEDIUM — cloned evidence relabelled with different candidate/subject/appointment/role escaped duplicate detection.

## Model

Immutable source identity is separated from contextual associations:
- source identity = `source_id` + source-content digest (from the `sources` registry)
- evidence identity = `evidence_id`
- associations = `subject`, `appointment_ref`, `role`, `decision_ref`

Two evidence records with the same source identity are legitimate **only** when the second declares `derived_from` pointing to the original evidence id. Otherwise `E-EVIDENCE-CLONE` is emitted. The canonical six-field signature remains for exact duplicate detection; `derived_from` must resolve to a known evidence id (`E-EVIDENCE-DERIVED-UNKNOWN`). No field is discarded or rewritten; provenance stays in state.

## Verified

relabelled clone without `derived_from` is blocked; explicit derived clone passes; a genuinely different source with the same contextual labels passes; deterministic repeated execution. Mutation M6 detected by canary C06 (exit 1).
