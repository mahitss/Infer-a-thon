# M001 V2.5 — NEW-D05-01 Root Cause

**Mission:** M001-TEAM-015  
**Evidence:** `tests/results/reproduction_v24.json`

## Reproduction (before patch)

Against a disposable V2.4 copy:
1. original source `src-e-po-C-P1-RESEARCH_OWNER` has immutable bytes and a recorded digest;
2. a second `source_id` `src-new-alias` was registered with **byte-identical content** and a matching digest;
3. cloned evidence `e-clone-repro` pointed at the second source and was relabelled to `C-P2:MODERATOR` (subject/role/appointment);
4. normal validation returned **`stage_b_role_ready=true`, zero issues, zero blocking errors**.

## Vulnerable function and data model

`source_registry_check()` and the evidence clone guard in `engine/validator.py` used
`source_key = (source_id, content_hash)`. Immutable content identity was therefore represented by a
mutable label: adding a new `source_id` created a new "source artifact" even though the bytes were identical.

Root cause: **conflating source artifact identity with source identifier**, and keying clone detection on that identifier rather than on the internally computed content digest.

## Correction

- Content identity is now the internally computed SHA-256 of actual bytes (`source_digest`).
- Duplicate content under a second id emits `E-SOURCE-CONTENT-DUPLICATE`; differing provenance emits `E-SOURCE-REUSE-REQUIRES-REVIEW`.
- Cross-candidate/role attribution for one content digest emits `E-SOURCE-ATTRIBUTION-MISMATCH`.
- Caller digests are never trusted without recomputation; stale hashes, substitutions and modified bytes remain blocked.
- Legitimate multi-assertion reuse must declare `derived_from` against the original evidence; no new source id may masquerade as an independent artifact.

No source bytes, evidence text or provenance fields are silently merged, trimmed or discarded.
