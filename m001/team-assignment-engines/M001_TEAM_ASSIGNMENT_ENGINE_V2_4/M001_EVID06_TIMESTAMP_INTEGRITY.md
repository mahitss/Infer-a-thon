# M001 V2.4 — EVID-06 Timestamp Integrity

**Mission:** M001-TEAM-013  
**Canonical:** EVID-06 / CORPUS-EVID-06 MEDIUM — evidence timestamp not bound to source/decision.

## Correction

The source model now distinguishes:
- event time: `source.authored_at`
- evidence acquisition time: `evidence.acquired_at`
- recording time: `evidence.recorded_at`

`evidence.timestamp` must equal `acquired_at`. Timezone-aware parsing is required, and
`authored_at <= acquired_at <= recorded_at` is enforced with `E-EVIDENCE-STALE`. Missing values emit
`E-EVIDENCE-TIMESTAMP-MISSING`; a mismatch between `timestamp` and `acquired_at` emits
`E-EVIDENCE-TIMESTAMP-MISMATCH`. Combination decisions must not precede the supporting evidence
acquisition (`E-EVIDENCE-STALE`). Equivalent UTC instants with different offsets compare equal.

No filesystem mtime is used as an authoring fact; no timestamp is invented or rewritten.

## Verified

acquisition before authored, recording before acquisition, missing/naive timestamps, timestamp mismatch, and combination-before-acquisition are all blocked; offset-equivalent and valid chronology pass. Mutation M2 detected by canary C02 (exit 1).
