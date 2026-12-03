# M001 V2.4 — ID-02 Unicode Identity Integrity

**Mission:** M001-TEAM-013  
**Canonical:** ID-02 / CORPUS-ID-02 MEDIUM — Unicode-equivalent candidate identifiers coexist.

## Policy position

Authoritative packs establish stable, unique human references but do not define a normalization policy. V2.4 therefore performs **conservative detection only** — it never rewrites, merges or normalizes a stored reference:

- NFC casefold key
- NFKC casefold key
- format-character-stripped NFC casefold key (catches zero-width variants)

Two distinct candidate refs sharing any key emit `E-CANDIDATE-IDENTITY-COLLISION` and block readiness. Display names are never used as identity.

## Unresolved policy decision

Full Unicode confusable mapping (e.g. Cyrillic vs Latin lookalikes) is not authoritative in the source documents. It is recorded as unresolved; such pairs remain distinct and are not silently merged. No severity is downgraded — this is documented as a limitation pending a governance decision.

## Verified

NFC/NFD equivalent pair, case variant, fullwidth compatibility variant and zero-width variant are all detected; valid international (CJK) refs pass; confusable lookalikes are not silently merged. Mutation M3 detected by canary C03 (exit 1).
