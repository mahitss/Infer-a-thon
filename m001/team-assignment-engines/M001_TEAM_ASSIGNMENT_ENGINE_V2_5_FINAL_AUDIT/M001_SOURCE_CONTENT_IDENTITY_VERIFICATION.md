# M001 V2.5 — Source Content Identity Verification

**Mission:** M001-TEAM-016  
**Evidence:** `tests/results/identity_reproduction.json`, source inspection of `engine/validator.py`

## Algorithm inspected

`source_digest(content) = SHA-256(content.encode('utf-8')).upper()`. `source_registry_check()` recomputes this value for every registered source; a stale, incorrect or unencodable digest produces `E-SOURCE-HASH-INVALID` / `E-SOURCE-CONTENT`. A `content_index` maps the computed digest to the first source id.

## Verified

- digest is computed from actual bytes, not copied from caller metadata
- stale hashes and modified bytes are rejected
- second source id with identical bytes emits `E-SOURCE-CONTENT-DUPLICATE` deterministically
- source identifiers cannot silently redirect to other content (`E-SOURCE-HASH-MISMATCH`, `E-SOURCE-UNKNOWN`)
- content identity (digest) and source-artifact identity (`source_id`, provenance) are separate concepts; differing provenance emits `E-SOURCE-REUSE-REQUIRES-REVIEW` rather than merging records
- no source bytes or provenance fields are rewritten

Unencodable (lone-surrogate) source content yields a structured `E-SOURCE-CONTENT` issue rather than an exception. Concurrency is not supported (single-threaded validation), so concurrent duplicate registration is not applicable and is not counted as a pass.

No new content-identity defect was found.
