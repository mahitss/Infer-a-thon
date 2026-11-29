# M001 V2.5 — Source Content Identity Model

**Mission:** M001-TEAM-015

## Layer A — Immutable content identity

`source_digest(content)` computes `SHA-256(content.encode('utf-8')).upper()` internally. The engine never trusts a caller-supplied digest: `source_registry_check()` recomputes and compares, emitting `E-SOURCE-HASH-INVALID` on mismatch or unencodable content. A `content_index` maps digest → first source id; a second id with the same digest emits `E-SOURCE-CONTENT-DUPLICATE`.

## Layer B — Source artifact identity

Each source record retains its stable `source_id`, content digest, `authored_at` provenance and integrity status. Byte-identical content with different provenance is not automatically an independent artifact: it additionally emits `E-SOURCE-REUSE-REQUIRES-REVIEW`, recording the unresolved Product Owner decision rather than inventing permission.

## Layer C — Source associations

Evidence associations (candidate, subject, appointment, role, derived evidence) are checked separately from source identity. `check_source_attribution()` binds each content digest to one candidate/role context; differing contexts emit `E-SOURCE-ATTRIBUTION-MISMATCH`. Records declaring `derived_from` are explicit secondary associations and are not treated as new source identities.

## Determinism and preservation

Digests are deterministic across repeated runs. Original source bytes and evidence fields are never rewritten; validation only reads and reports. Concurrency is not supported by the single-threaded validator, so duplicate registration under concurrent operations is not applicable and is recorded as such.
