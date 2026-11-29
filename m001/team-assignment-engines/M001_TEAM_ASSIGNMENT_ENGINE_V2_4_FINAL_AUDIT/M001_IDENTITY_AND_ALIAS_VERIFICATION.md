# M001 V2.4 — Identity and Alias Verification

**Mission:** M001-TEAM-014  
**Evidence:** `tests/results/deep_six_finding_results.json`, `tests/results/direct_six.json`

## ID-02 collision detection

`identity_keys()` computes NFC-casefold, NFKC-casefold and format-stripped NFC-casefold keys. Two distinct candidate references sharing any key emit `E-CANDIDATE-IDENTITY-COLLISION` and block readiness. No reference is normalized, merged or rewritten in state.

- NFC/NFD pair, case variant, fullwidth compatibility variant and zero-width variant: blocked.
- Valid international (CJK) refs: accepted.
- Confusable lookalikes (Cyrillic vs Latin): still pass with zero errors — deliberately out of contract pending Product Owner decision N-13. Collision detection is not human identity resolution.

## ID-07 alias integrity

`aliases` maps `alias_ref -> canonical_ref` with a verified `IDENTITY_ALIAS` evidence record bound to the canonical subject. Resolution is applied in role records, appointments, evidence binding and combination-approval keys.

- Valid explicit alias: passes.
- Duplicate/conflicting alias ownership and unverified alias evidence: blocked.
- Alias-split roles without exact combination approval: `E-COMBINATION-APPROVAL-MISSING`.
- Unknown alias refs fail closed (`E-CANDIDATE-UNKNOWN`).

## Residual

NEW-ID07-01 (LOW): combination-review evidence subject is built from the raw `ca.candidate_ref` rather than the resolved canonical ref, so canonical-subject evidence is falsely rejected and alias-subject evidence accepted for that evidence type. This is a consistency defect, not an appointment bypass; the role/appointment/acceptance paths resolve aliases correctly.

No identity was invented and no display name was used as an identity source.
