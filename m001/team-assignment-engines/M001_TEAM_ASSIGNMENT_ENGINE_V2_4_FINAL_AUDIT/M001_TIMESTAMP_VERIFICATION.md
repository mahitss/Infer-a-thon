# M001 V2.4 — Timestamp Verification

**Mission:** M001-TEAM-014  
**Evidence:** `tests/results/deep_six_finding_results.json`, `tests/results/direct_six.json`

## Model enforced

Source `authored_at`, evidence `acquired_at`, evidence `recorded_at` and `evidence.timestamp` are separate fields. Validator requires timezone-aware parsing, `authored <= acquired <= recorded`, and `timestamp` to denote the acquisition instant. Combination decisions must not precede supporting evidence acquisition. No filesystem mtime is consulted and no timestamp is invented.

## Verified

Missing, invalid, naive, stale, conflicting and substituted dates are blocked; equivalent UTC instants expressed with different offsets compare consistently in the ordering check; evidence copied with altered dates is detected; chronological violations are blocked.

## Residual

NEW-EVID06-01 (LOW): `timestamp == acquired_at` is evaluated as raw string equality, so the same instant written as `+00:00` and `+05:30` is falsely rejected with `E-EVIDENCE-TIMESTAMP-MISMATCH`. Recommendation: compare parsed instants. This is a false-rejection/consistency defect, not a fail-open.

Freshness windows (how old evidence may be) remain an explicit Product Owner decision N-10. `E-EVIDENCE-STALE` in V2.4 means chronology violation, not evidence age; a 2020 acceptance with 2026 decision timestamps still passes. No numeric window was selected by this audit.
