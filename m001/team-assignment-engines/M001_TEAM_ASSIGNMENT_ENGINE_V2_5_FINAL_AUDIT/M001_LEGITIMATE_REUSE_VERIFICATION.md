# M001 V2.5 — Legitimate Reuse Verification

**Mission:** M001-TEAM-016

## No blanket ban

Genuinely different source bytes with similar content are accepted as distinct evidence; the engine does not reject records merely because textual content resembles another record. Repeated content is rejected only when it is registered under a second source id or attributed to a different candidate/role without an explicit association.

## Supported single-source multi-assertion

One immutable source may support multiple assertions only through an explicit `derived_from` reference to the original evidence record:

- each association retains its own subject, role, appointment and provenance fields
- `check_source_attribution()` skips records with `derived_from`, treating them as secondary associations rather than new identities
- the original source id and digest are preserved; no new authenticated artifact is manufactured

Auditor tests confirm a legitimate derived association passes with zero issues, while an unapproved shared source with relabelled evidence is blocked with `E-EVIDENCE-CLONE` and `E-SOURCE-ATTRIBUTION-MISMATCH`.

## Unresolved policy

Cross-candidate reuse is **not** granted. Where policy does not define legitimate cross-candidate reuse, V2.5 fails closed and emits `E-SOURCE-REUSE-REQUIRES-REVIEW`. No approval, waiver or Product Owner decision was invented by this audit; the existing N-10/N-13/N-14 decisions remain UNDECIDED. A derived-from cross-candidate case remains inconclusive pending that policy.
