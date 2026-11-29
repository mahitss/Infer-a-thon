# M001 V2.5 — Duplicate Content and Reuse Policy

**Mission:** M001-TEAM-015

## Policy basis

Authoritative role/staffing packs require explicit Product Owner documentation for multi-role accountability and distinct evidence-type handling. They do not define a general right to reuse one source artifact across candidates. V2.5 therefore fails closed on cross-candidate reuse and records the unresolved decision.

## Outcomes

| Situation | Outcome | Code |
|---|---|---|
| identical bytes, new source id, same candidate | blocked | `E-SOURCE-CONTENT-DUPLICATE` |
| identical bytes, new source id, different candidate/subject/role/appointment | blocked | `E-SOURCE-CONTENT-DUPLICATE` + `E-SOURCE-ATTRIBUTION-MISMATCH` |
| identical bytes with different provenance metadata | blocked pending review | `E-SOURCE-REUSE-REQUIRES-REVIEW` |
| declared digest stale or incorrect | blocked | `E-SOURCE-HASH-INVALID` |
| evidence hash differs from source digest | blocked | `E-SOURCE-HASH-MISMATCH` |
| source bytes modified | blocked | `E-SOURCE-HASH-INVALID` |
| genuinely different bytes with similar content | accepted as distinct evidence | none |
| one source, multiple assertions via explicit `derived_from` | accepted | none |
| unapproved shared source with relabelled evidence | blocked | `E-EVIDENCE-CLONE` + attribution error |
| unverified/cyclic derived parent | blocked | `E-EVIDENCE-DERIVED-UNVERIFIED` / `E-EVIDENCE-DERIVED-CYCLE` |

No record is silently merged and no provenance is discarded. Where policy does not define legitimate cross-candidate reuse, V2.5 fails closed and records the decision as unresolved rather than granting permission.
