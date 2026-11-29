# M001 V2.5 — NEW-D05-01 Independent Closure Report

**Mission:** M001-TEAM-016  
**Evidence:** `tests/results/direct_repro.json`, `tests/results/identity_reproduction.json`

## Original exploit reproduced on V2.4

Against a disposable V2.4 copy, a second source id was registered with byte-identical content and a matching digest; a new evidence record was relabelled to `C-P2:MODERATOR` (subject, role, appointment) and submitted through normal validation. Result: **`stage_b_role_ready=true`, zero issues, zero blocking errors**. Root cause: clone detection keyed on mutable `source_id`, conflating artifact identity with identifier.

## Equivalent attack on V2.5

The same attack against V2.5 returns **`stage_b_role_ready=false`** with blocking codes `E-SOURCE-CONTENT-DUPLICATE` and `E-SOURCE-ATTRIBUTION-MISMATCH` (2 blocking errors). Independently reproduced by the auditor and by the identity stream.

## Verified mechanism

- `source_digest()` computes SHA-256 from actual bytes; caller digests are recomputed and never trusted.
- `source_registry_check()` maintains a digest→first-source-id index; duplicate content under a second id emits `E-SOURCE-CONTENT-DUPLICATE`; differing provenance adds `E-SOURCE-REUSE-REQUIRES-REVIEW` (unresolved PO decision, not permission).
- `check_source_attribution()` binds each content digest to one candidate/role context; differences emit `E-SOURCE-ATTRIBUTION-MISMATCH`.
- Explicit `derived_from` remains the only legitimate multi-assertion path; clones without it emit `E-EVIDENCE-CLONE`.

## Result

32 of 37 V2.5 identity/provenance cases reproduced secure; 5 are inconclusive by design (unresolved policy/concurrency). **No new defect was found.** NEW-D05-01 is independently closed.
