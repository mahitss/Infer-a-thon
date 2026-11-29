# M001 V2.4 — Source and Evidence Integrity Verification

**Mission:** M001-TEAM-014  
**Evidence:** `tests/results/deep_six_finding_results.json`, `reports/DEEP_SIX_AGENT_NOTES.md`

## Source hash model

`source_digest(content)` computes deterministic `SHA-256(content.encode('utf-8')).upper()`.
`source_registry_check()` verifies each source's declared digest against its own bytes, checks `source_id` key/field consistency, and returns the registry used for evidence validation.

## Verified

- recorded digest matches source bytes; stale hash, copied hash from another source, substituted source and missing source are blocked
- derived evidence preserves the original source relationship when `derived_from` is explicit
- repeated executions produce identical digests and results; inputs are never mutated

## Residual limitations (auditor-authored)

- **NEW-EVID03-01 (LOW):** source content containing unpaired surrogates raises `UnicodeEncodeError` instead of a structured `E-SOURCE-*` issue; CLI happens to catch it but emits a non-conforming code.
- **NEW-EVID03-02 (LOW):** when `source_id` is valid, a contradictory/dangling `source_ref` is tolerated; provenance fields can disagree undetected.
- **NEW-D05-01 (MEDIUM):** clone detection keys on `(source_id, content_hash)`. Adding a new source id with byte-identical content and matching digest, then relabelling subject/role/appointment, passes with zero issues. Keying on a source-content identity invariant independent of `source_id` would close this.
- **NEW-D05-02 (LOW):** `derived_from` cycles, self-reference and incompatible parents are accepted.

## Trust-anchor limitation

V2.4 verifies that evidence hashes match source bytes **supplied in the same state document**. It does not compare against an independent trusted digest feed, so an attacker able to edit both source and evidence can forge consistency. The authoritative register's requirement for a trusted digest feed remains a human/configuration dependency, not a code closure.

No participant data or real evidence was used; all fixtures are marked `SYNTHETIC_TEST_DATA`.
