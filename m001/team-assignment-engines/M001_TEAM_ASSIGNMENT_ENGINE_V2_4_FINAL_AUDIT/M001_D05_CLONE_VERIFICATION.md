# M001 V2.4 — D-05 Clone Verification

**Mission:** M001-TEAM-014  
**Evidence:** `tests/results/deep_six_finding_results.json`, auditor's direct reproduction

## Canonical behaviour verified

Source identity is separated from contextual labels. A second evidence record with the same source id and digest but a different subject/appointment/candidate/role is blocked with `E-EVIDENCE-CLONE` unless it declares `derived_from`. Explicit derived associations are accepted; genuinely different source bytes with similar content are not falsely rejected.

## Auditor-authored new defect (MEDIUM)

`NEW-D05-01`: clone detection keys on `(source_id, content_hash)`. An attacker can register a **new source id** holding byte-identical content with a matching digest, then relabel the evidence to another subject/appointment/candidate/role. The result is `stage_b_role_ready=True` with zero issues — independently reproduced in this audit. This defeats the stated D-05 safeguard with one additional step and permits re-attribution of one immutable artifact to another human.

Recommended correction: key clone detection on a source-content identity invariant that is independent of the mutable `source_id` label (for example the digest alone, with explicit `derived_from` as the multi-association escape hatch).

## Other residuals (LOW)

`derived_from` cycles, self-reference, unrelated parent sources and incompatible parent evidence types are accepted; `E-EVIDENCE-DERIVED-UNKNOWN` only checks membership. Provenance narratives can therefore be fabricated while appearing compliant.

## Conclusion

The canonical D-05 fix is verified, but the finding is **not fully closed**: a new MEDIUM bypass remains and requires a focused patch before V2.4 can be relied upon for evidence-provenance claims.
