# M001 V2.4 — Six-Finding Independent Closure Matrix

**Mission:** M001-TEAM-014  
**Evidence:** `tests/results/deep_six_finding_results.json`, `tests/results/direct_six.json`

| Finding | Canonical V2.4 behaviour | Auditor result | Status |
|---|---|---|---|
| EVID-03 | source registry recomputes SHA-256 from bytes; stale/copied/substituted/missing sources blocked | 9 canonical/auditor cases secure; new LOW residuals (surrogate handling, dangling source_ref) | **Canonically verified**; residuals NEW-EVID03-01/02 |
| EVID-06 | authored/acquired/recorded chronology; timezone-aware comparison; decision ordering | 9 secure, 1 defect (string equality for instant comparison), 2 not-applicable (freshness policy N-10) | **Canonically verified**; residual NEW-EVID06-01 |
| ID-02 | NFC/NFKC/casefold/zero-width collision detection without rewriting | 9 secure, 1 not-applicable (confusable mapping N-13) | **Verified**; confusable policy remains human decision |
| ID-07 | explicit verified alias registry; conflicts/unverified aliases blocked; alias split requires exact approval | 10 secure, 2 defects (combination-review subject not alias-resolved; LOW) | **Canonically verified**; residual NEW-ID07-01 |
| D-04 | glyphless Hangul fillers excluded; other scripts preserved | 15/15 secure | **Verified** |
| D-05 | source-identity clone detection with explicit `derived_from` | canonical clone cases blocked; 5 auditor-authored defects including NEW-D05-01 MEDIUM (identical bytes under a new source id) | **Canonically verified, not fully closed** |

Totals: 74 auditor cases — 61 reproduced-secure, 10 defects, 3 not-applicable; all inputs immutable and all completed cases deterministic. Six new residuals: 1 MEDIUM, 5 LOW. No canonical severity was changed and no finding was closed without reproduction evidence.

The six canonical V2.4 reproductions behave as documented. New auditor-authored edge cases demonstrate that some controls can be evaded by one additional step (for example renaming a source id); those residuals are recorded in `M001_FINAL_DEFECT_REGISTER.json` and require a focused follow-up.
