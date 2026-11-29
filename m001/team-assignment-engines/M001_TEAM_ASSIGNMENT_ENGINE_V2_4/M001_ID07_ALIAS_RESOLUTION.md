# M001 V2.4 — ID-07 Alias Resolution

**Mission:** M001-TEAM-013  
**Canonical:** ID-07 / CORPUS-ID-07 MEDIUM — one human split into several identities avoided combination approval.

## Model

An explicit `aliases` registry maps `alias_ref -> canonical_ref` with `active` and an `evidence_id` referencing a verified `IDENTITY_ALIAS` evidence record whose subject is the canonical candidate. Rules:
- alias refs must be unique and unambiguous; conflicting mappings emit `E-ALIAS-CONFLICT`
- unknown/inactive canonical, missing/unverified evidence emits `E-ALIAS-CANONICAL-UNKNOWN` / `E-ALIAS-UNVERIFIED`
- unknown aliases used in roles/appointments fail closed as `E-CANDIDATE-UNKNOWN`
- all role, appointment, evidence and combination-approval candidate refs resolve through the alias map to the canonical identity before grouping, so aliases cannot create extra humans or bypass combination approval
- no identity is inferred from similar names

## Verified

valid alias passes; conflicting and unverified aliases block; alias-split roles without exact combination approval emit `E-COMBINATION-APPROVAL-MISSING`; unknown alias fails closed. Mutation M4 (bypass alias registry) detected by canary C04 (exit 1).
