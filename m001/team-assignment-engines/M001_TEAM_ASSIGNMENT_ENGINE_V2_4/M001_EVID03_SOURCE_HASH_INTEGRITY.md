# M001 V2.4 — EVID-03 Source Hash Integrity

**Mission:** M001-TEAM-013  
**Canonical:** EVID-03 / CORPUS-EVID-03 MEDIUM — format-only hash accepted.

## Root cause

V2.3 checked only `re.fullmatch('[0-9a-fA-F]{64}')`. A syntactically valid but unrelated hash (`'0'*64`) passed, and dangling evidence escaped hash checks entirely.

## Correction

A `sources` registry in state holds immutable source artifacts: `source_id`, raw `content`, `content_hash`, `authored_at`. The validator recomputes `SHA-256(content.encode('utf-8'))` deterministically and requires:
- `E-SOURCE-HASH-INVALID` when a source's declared digest does not match its own content.
- `E-SOURCE-UNKNOWN` when evidence references an absent source.
- `E-SOURCE-HASH-MISMATCH` when evidence hash differs from the source digest.
- `E-SOURCE-ID-MISMATCH` when source key/field disagree.

Original source bytes are never rewritten; the engine only reads and compares.

## Verified

stale hash, copied hash from another source, tampered source content, source substitution, unknown source all blocked; valid source passes. Mutation M1 (disable hash comparison) detected by canary C01 (exit 1).
