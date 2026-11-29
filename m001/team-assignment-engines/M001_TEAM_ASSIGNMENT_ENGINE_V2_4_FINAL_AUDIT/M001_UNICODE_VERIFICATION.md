# M001 V2.4 — Unicode Verification

**Mission:** M001-TEAM-014  
**Evidence:** `tests/results/deep_six_finding_results.json`

## Glyphless Hangul (D-04)

`GLYPLESS_CODEPOINTS` excludes U+115F, U+1160, U+3164 and U+FFA0 from base content in `meaningful_text()`. All four standalone and mixed-only inputs are rejected in basis, rationale and contact fields (`E-DECISION-EVIDENCE-EMPTY`, `E-ESCALATION-CONTACT`). Meaningful Hangul (`제품 소유자의 결정 문서 — 승인됨`) is accepted.

## Regression of legitimate Unicode

Accepted with zero issues: Indic scripts including conjuncts/viramas/dependent vowel signs, Arabic RTL text with legitimate directional marks, accented Latin in NFC and NFD, valid ZWJ emoji sequences (profession and family), and other scripts. No script is broadly rejected. Input text is never trimmed, normalized or rewritten by the predicate.

## Identity Unicode (ID-02)

NFC/NFD, NFKC and zero-width equivalence detection blocks collisions without merging identities; valid international refs pass. Unicode confusable lookalikes remain an explicit human decision (N-13), not a silent code policy.

## Result

15/15 D-04 cases reproduced secure; 9/10 ID-02 cases secure (one not-applicable confusable case). No new Unicode content defect was found beyond the previously documented confusable-policy boundary.
