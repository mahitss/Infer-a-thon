# M001 V2.4 — D-04 Hangul Filler Content Validation

**Mission:** M001-TEAM-013  
**Canonical:** D-04 MEDIUM — U+115F/U+1160/U+3164/U+FFA0 are Unicode category `Lo` but glyphless, satisfying `meaningful_text()`.

## Correction

A targeted `GLYPLESS_CODEPOINTS` set excludes the four Hangul filler code points from base content. `meaningful_text()` now requires at least one character in a base category (L/N/P/S) that is not in that set. This is a documented, tested policy — no entire script is rejected and no input is trimmed or rewritten.

## Verified

standalone fillers in basis and contact are rejected (`E-DECISION-EVIDENCE-EMPTY`, `E-ESCALATION-CONTACT`); meaningful Hangul (`제품 소유자의 결정 문서 — 승인됨`), mixed filler-plus-text, Indic/Arabic, NFC/NFD accented text and ZWJ emoji all pass. Mutation M5 detected by canary C05 (exit 1).
