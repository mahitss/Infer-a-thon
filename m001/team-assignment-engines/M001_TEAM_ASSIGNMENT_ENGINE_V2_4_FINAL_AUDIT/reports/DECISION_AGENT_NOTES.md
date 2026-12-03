# M001-TEAM-014 - Decision Agent Notes

**Role:** Independent research-governance auditor at the decision boundary
**Date:** 2026-11-29
**Decision status:** UNDECIDED for every item below
**Outputs:** `analysis/decision_boundary.json`, `analysis/stage_b_reconciliation.json`, this file

## 1. Boundaries and method

- Work was confined to the M001-TEAM-014 final-audit directory. Nothing was written to V1-V2_4, prior audits, the register, fixtures or Git. Only the three declared outputs were written.
- Sources were read-only. Source locations are shown as symbolic roots (`[V24_ROOT]`, `[V23_REGISTER]`, `[STAGE_B_RECON]`, `[ROLE_PACK]`, `[STAFFING_PACK]`, `[AUTH_GATE]`, `[OPS_PACK]`); personal filesystem paths are redacted.
- Python execution used `PYTHONDONTWRITEBYTECODE=1`. The V2.4 validator was loaded read-only and `validate_state()` was run in memory against unmodified fixtures and deep-copied in-memory mutations. No files were created by that execution.
- No severity was downgraded. No decision was invented, selected or closed. No numeric freshness window was chosen. No revocation policy was invented. Stage B is **not** declared ready.

## 2. Decision boundary - summary

| Finding | Register status | V2.4 claim | Auditor position | Decision |
|---|---|---|---|---|
| N-13 canonical identity / confusables | open_pending_human_decision (MEDIUM) | PARTIAL | Partial, NOT closed | UNDECIDED |
| N-10 freshness / expiry | open_pending_human_decision (MEDIUM) | NO | Open, human decision required | UNDECIDED |
| N-14 revocation / history | open_pending_human_decision (MEDIUM) | NO | Open, human decision required | UNDECIDED |

The authoritative packs establish stable human accountability, explicit Product Owner appointment and evidence-type separation. They do **not** define a Unicode identity authority, an evidence freshness policy or a decision-lifecycle/revocation policy. Code and passing tests cannot supply those decisions.

## 3. N-13 - confusable-character / canonical identity policy

### What requires Product Owner or human approval

1. **Identity authority:** what constitutes one canonical human across role, appointment, combination-approval, evidence and alias records. The role charter and staffing pack require named humans and explicit PO appointment, but provide no canonical identifier or normalization rule.
2. **Normalization contract:** which equivalence classes are the same subject (the engine already detects NFC, NFKC, casefold and format-character-stripped forms), and whether the contract remains detection-only or permits canonicalization/merge of stored references.
3. **Confusable-character policy:** whether visually confusable but Unicode-distinct code points (for example Cyrillic versus Latin lookalikes) must collide; which confusable dataset and version is authoritative; how legitimate homoglyphs in international names are adjudicated; whether a hit blocks or only warns.
4. **Alias authority:** who may declare and verify an alias-to-canonical mapping, which evidence/authority is acceptable, whether self-declaration is allowed, and what revoking an alias means.
5. **Display-label policy:** the engine never infers identity from names; decide whether that prohibition is permanent.
6. **Waiver process:** how a documented pair of genuinely distinct humans with equivalent or confusable refs is approved and recorded.

### What the engine guarantees today (verified)

- `identity_keys()` derives three detection keys: NFC+casefold, NFKC+casefold, and NFC+casefold after removing Unicode format characters (category `Cf`). It never rewrites, merges or normalizes a stored reference.
- `candidate_registry_check()` emits `E-CANDIDATE-IDENTITY-COLLISION` when distinct refs share a key. Verified blocking fixtures: NFC/NFD, case, fullwidth compatibility and zero-width variants. `id02_valid_international.json` (CJK) passes.
- `alias_registry_check()` requires an exact alias key, an active known canonical, and a VERIFIED `IDENTITY_ALIAS` evidence record whose subject is the canonical; it emits `E-ALIAS-REF-INVALID`, `E-ALIAS-CANONICAL-UNKNOWN`, `E-ALIAS-UNVERIFIED` and `E-ALIAS-CONFLICT`.
- `resolve_identity()` resolves aliases explicitly and with no inference, and is used in roles, appointments, approvals and evidence bindings before grouping.
- Verified: `id07_valid_alias` passes; `id07_alias_split_requires_approval` blocks with `E-COMBINATION-APPROVAL-MISSING`; conflicting, unverified and unknown aliases block.
- Schema and policy contain no identity authority or normalization fields.

### What remains ambiguous

- **Verified by execution:** `id02_confusable_lookalike.json` returns `stage_b_role_ready=true` with zero error codes. Visual lookalikes are **not** detected.
- No authoritative confusable source or version exists in the governing documents.
- Whether NFKC compatibility folding and casefold are appropriate for all scripts is undecided.
- Whether a collision can be waived, by whom, and with what evidence is undecided.
- Whether alias evidence with only "meaningful text" recording authority is a trustworthy identity authority is undecided.
- Whether canonicalization would alter evidence binding and historical audit records is undecided.

### Scenarios that must remain blocked pending approval

- Two candidate identities sharing any implemented detection key (no waiver until a decision exists).
- Any visually confusable but Unicode-distinct pair: currently passes, so Stage B must not be claimed for such a state.
- An internally consistent identity split without an explicit, verified, PO-authoritative alias mapping.
- Conflicting, unverified/inactive or unknown-canonical aliases.
- Any "fix" that silently rewrites or merges refs or evidence subjects.
- Any claim that ID-02/ID-07 code changes close N-13.

### Decision options (all UNDECIDED)

| Option | Consequence summary | Dependent gates |
|---|---|---|
| N13-A Detection-only plus explicit aliases; confusables documented as a limitation | Canonical variants and bad aliases keep blocking; confusable states still pass; N-13 stays open | PO acceptance of limitation; corpus expectation update; governance sign-off, no severity change |
| N13-B Authoritative confusable mapping as an extra collision key | Lookalikes block; false-positive risk and waiver workflow; version-pinned dataset; corpus re-run | PO approval of source/version; waiver process and owner; code/policy/schema change and verification |
| N13-C Canonical-subject model with governed merge and evidence rebinding | Strongest guarantee; changes identities/history; mis-merge risk | PO decision on authority/migration; N-14 lifecycle decision; audit-preservation design |
| N13-D Defer with a documented manual hold on all lookalike states | No false readiness; operational delay | PO decision scheduled; documented hold procedure and owner |

## 4. N-10 - evidence freshness windows

### What requires Product Owner or human approval

- Per-evidence-type maximum age, validity interval, `valid_until` or revalidation trigger (the register forbids inferring a window from code).
- Freshness for decision records: candidate acceptance, PO approval, formal appointment, combination approval.
- The authoritative clock/timestamp and timezone/skew rules, and whether freshness is measured against validation time, decision time or acquisition time.
- The consequence of exceeding a window: hard block, warning only, expiry with revalidation, or archival with a documented limitation.
- Who may renew/revalidate, with what evidence; and how expiry interacts with historical visibility (N-14).

### What the engine guarantees today (verified)

- `valid_timestamp()` requires timezone-aware ISO-8601; naive timestamps are rejected.
- Ordering is enforced: `authored_at <= acquired_at <= recorded_at`; `evidence.timestamp == acquired_at`; combination decision not before evidence acquisition or candidate acceptance for held roles; `candidate_accepted_at <= product_owner_approved_at <= formal_appointed_at`.
- Codes `E-EVIDENCE-STALE`, `E-EVIDENCE-TIMESTAMP-MISSING` and `E-EVIDENCE-TIMESTAMP-MISMATCH` implement these chronology checks. Fixtures `ev06_acquired_before_authored`, `ev06_missing_timestamps`, `ev06_timestamp_mismatch` block; `ev06_valid_timestamps` and `ev06_equivalent_offsets` pass.
- No filesystem mtime is used; no timestamp is invented or rewritten.
- **Verified in-memory mutation:** a 2020 acceptance with later 2026 PO/formal timestamps returns `stage_b_role_ready=true` with zero errors (the ST-02 pattern). No freshness, expiry or window field exists in policy or schema, and no wall-clock comparison occurs.
- Important: `E-EVIDENCE-STALE` currently means contradictory chronology, **not** evidence age. It must not be presented as a freshness control.

### Evidence types needing limits, and why

| Evidence / decision | Why a limit is needed |
|---|---|
| CANDIDATE_ACCEPTANCE / `candidate_accepted_at` | Acceptance may no longer reflect current willingness; ST-02 shows obsolete acceptance supporting a current appointment |
| PRODUCT_OWNER_APPROVAL / `product_owner_approved_at` | Old approval can support a role the PO no longer endorses |
| FORMAL_APPOINTMENT / `formal_appointed_at` | Role completeness relies on a current formal record |
| ONBOARDING | Availability, confidentiality, conflict disclosure and training can lapse |
| COMBINATION_REVIEW / `decision_timestamp` | A stale review can authorize a combination that has changed |
| EVIDENCE_SEPARATION, DECISION_BASIS | Conditional combination gates need current support |
| IDENTITY_ALIAS | Alias mappings can be revoked/superseded (N-13/N-14 boundary) |
| Source artifacts (`sources`, `authored_at`) | Old source content may be presented as current support |

### Authoritative clock - UNDECIDED

Candidates present in state: `source.authored_at` (event), `evidence.acquired_at` (acquisition; `timestamp` must equal it), `evidence.recorded_at` (recording), decision timestamps, and validation-run wall clock (not currently consulted). The engine supplies no clock. Any choice requires a PO decision; a wall-clock choice also requires a determinism/timezone policy.

### Consequences of different windows (no numbers selected)

- **No window (current):** indefinite reuse; ST-02-style states pass; temporal claims unsupported.
- **Short absolute age:** stronger currency, higher revalidation burden, readiness can flip to NOT READY over time.
- **Long absolute age:** fewer interruptions, stale or withdrawn willingness remains usable, weaker integrity.
- **Relative to decision sequence:** blocks obsolete acceptance supporting later decisions and preserves determinism; does not catch evidence aging after the last decision.
- **Anchored to validation wall clock:** detects aging at each run but makes the same state yield different verdicts; needs a documented clock/timezone.
- **Per-type vs uniform:** precise but more governance decisions, versus simpler but potentially too strict or too lax.
- **Expiry action:** hard block (strong gate, operational halt), warning (flexible, weak protection), revalidation required (needs auditable renewal history, see N-14).

### Scenarios that must remain blocked pending approval

ST-02-style obsolete-acceptance states; any numeric window without a PO decision; any claim that `E-EVIDENCE-STALE` enforces age; any claim that timezone validity equals freshness; any state exceeding a future approved window until revalidated.

### Decision options (all UNDECIDED)

| Option | Consequence summary | Dependent gates |
|---|---|---|
| N10-A Document limitation; chronology only; no window | Current behavior persists; N-10 open; deterministic | PO acceptance; corpus expectation; explicit stale-acceptance hold |
| N10-B Per-type absolute age vs validation clock | Detects aging; time-dependent verdicts; renewal workflow | PO decision on each limit and clock; schema/policy; determinism policy |
| N10-C Relative decision-sequence freshness | Blocks obsolete acceptance; deterministic; no post-decision aging detection | PO decision on intervals/ordering; code and corpus rebuild |
| N10-D Expiry plus renewal/revalidation fields | Strongest lifecycle control; highest burden; needs N-14 | PO decision on validity fields/authority; N-14 decision; full verification |

## 5. N-14 - revocation and decision history

### What requires Product Owner or human approval

- Which records may be revoked/superseded (evidence, role appointment, PO approval, combination approval, alias) and what each state means.
- **Prospective vs historical revocation:** whether revocation affects only future decisions or invalidates past decisions and derived authorizations.
- **Prior-decision visibility:** whether revoked/superseded decisions appear in current-state views, reports, audit history only, or both, and for how long.
- **Effect on appointments/approvals:** which authorizations cease to count, whether combination approval must be re-obtained, whether readiness flips immediately.
- **Audit-history preservation:** append-only history, no overwrite/delete of prior decisions, required fields (for example `revoked_by`, `revoked_at`, `supersedes`, `effective_from`, `effective_until`), and retention aligned with the still-undecided retention/withdrawal policy.
- Who may revoke, with what evidence/rationale; whether scheduled/future-dated revocation is allowed and whether `revoked_at` must be a valid timestamp.
- Interaction with participant withdrawal/deletion and with N-10 expiry.

### What the engine guarantees today (verified)

- Only evidence records carry lifecycle fields: schema permits `revoked` (boolean) and `revoked_at` (string/null) on evidence only.
- `evidence_check()` emits `E-EVIDENCE-REVOKED` when `revoked is true` or `revoked_at` is non-null; `acceptance_revoked.json` returns `stage_b_role_ready=false` with that code.
- `revoked_at` is checked for presence only, not timestamp validity; no scheduling semantics.
- **Verified in-memory mutations:** adding `revoked_at` to a role, `revoked` to an appointment, or `supersedes` to a combination approval yields `E-SCHEMA` (additionalProperties=false). Fail-closed, but not a governance semantic.
- No effective interval, `supersedes`, as-of evaluation or decision log exists; readiness uses one current snapshot. No `revoked_by` field.

### Ambiguities and blocked scenarios

- Schema rejection is robustness, not closure; the register explicitly says evidence revocation is not closure of N-14.
- Whether a revoked acceptance invalidates an already-recorded formal appointment, and whether revoked combination approvals remain valid historically, are undecided.
- Whether prior decisions remain visible in current-state reports, and how long history must be kept after withdrawal/deletion, are undecided (retention options in `[AUTH_GATE]` are themselves undecided).
- The separate `[DECISION_PACK_V2]` workstream uses append-only events and no mutable status on immutable evidence, but that is context for another workstream, **not** an approved M001 team-assignment revocation policy; it must not be imported as a decision.
- Blocked pending approval: any role/appointment/combination/alias lifecycle metadata (currently E-SCHEMA); any claim that evidence revocation closes N-14; any retroactive invalidation without a decided rule; any deletion/overwrite used as revocation; any assumption that dependent authorizations survive revocation; any claim that future-dated revocation is supported.

### Decision options (all UNDECIDED)

| Option | Consequence summary | Dependent gates |
|---|---|---|
| N14-A Evidence-only revocation; limitation documented; N-14 stays open | Revoked evidence keeps blocking; lifecycle states remain schema-rejected; no history model | PO acceptance; explicit hold; no severity change |
| N14-B Prospective-only with append-only `revoked_at`/`revoked_by` | Past decisions/history visible; current readiness from active records; needs as-of rules | PO decision on authority/evidence/metadata; schema and policy; N-10 and retention alignment |
| N14-C Retroactive/supersession with effective intervals | Invalidates derived authorizations with lineage; high complexity; prior reports need handling | PO decision on supersedes/intervals; N-10; audit design; corpus rebuild |
| N14-D Full append-only decision-event log with as-of queries | Highest assurance; highest burden; migration and retention rules needed | PO approval; storage/backup/retention and consent-withdrawal gates; independent verification |

## 6. Verification of six-of-nine remediation progress

- `[V23_REGISTER]`: 34 rows, 27 MEDIUM / 7 LOW, 29 originally open / 5 verified_closed, zero severity downgrades. Current statuses: 9 verified_closed_v23, 7 accepted_documented_limitation, 10 open_pending_human_decision, 6 open, 1 open_documented_limitation, 1 invalid_fixture_no_engine_residual. Nine rows mark `blocks_stage_b=true`: N-07, N-09, N-10, N-13, N-14, CORPUS-EVID-03, CORPUS-EVID-06, CORPUS-ID-02, CORPUS-ID-07. Counts match the register summary.
- The reported **six-of-nine technical progress is substantiated as code changes with passing tests**: N-07, N-09, CORPUS-EVID-03, CORPUS-EVID-06, CORPUS-ID-02, CORPUS-ID-07. N-13 is partial; N-10 and N-14 are open human decisions.
- It is **not** substantiated as governance closure:
  - N-07/CORPUS-EVID-03: digest is recomputed from source content inside the same state file - internal consistency, not an independent trusted digest feed. The register's contract decision is still unconfirmed.
  - N-09/CORPUS-EVID-06: chronology is enforced; age/freshness is not. `E-EVIDENCE-STALE` is not a freshness control.
  - N-13/CORPUS-ID-02: confusable lookalike passes with zero errors.
  - CORPUS-ID-07: alias model works, but alias authority is undefined.
- No row was closed or downgraded by this audit.

## 7. Remaining Stage B blockers - classification

| Blocker | Classification | Basis |
|---|---|---|
| N-13 confusables / identity authority | Product Owner decision | Detection only; confusable lookalike passes; no identity policy |
| N-10 freshness windows | Product Owner decision | No window, no authoritative clock; old acceptance passes |
| N-14 revocation / history | Product Owner decision | Evidence-only revocation; lifecycle fields schema-rejected |
| Topology PROPOSED | Product Owner decision | `require_topology_approved_for_stage_b=true`; `E-TOPOLOGY-UNAPPROVED` |
| Five roles UNASSIGNED; Research Owner conversation-only; zero appointments | human appointment | `E-APPOINTMENT-MISSING`; PO must appoint named humans; AI cannot hold accountability |
| Storage location / encryption not configured or verified | storage-encryption configuration | No location created; encryption not claimed active; connected services not approved |
| ACLs / least privilege / access logging not configured | access-control requirement | No active access list; requirements stated but not implemented |
| Backups, retention period, deletion trigger/deadline, deletion verification | backup-retention requirement | All undecided; no deletion promise without configuration |
| Withdrawal contact/cutoff, consent revisions, recording-off and quotation opt-in | consent-withdrawal safeguard | Procedure inactive; placeholders only; revisions not applied |
| Recruitment/field validation/M002 authorization, official brief, D-PO dispositions, ADR Amendment A | other operational dependency | Engine hardcodes both authorizations false; separate human decisions |
| Evidence source trust anchor / residual freshness claim on N-07/N-09 | Product Owner decision | Source content and digest supplied together; no independent feed; caveat, not an extra register row |

## 8. Conclusion

Stage B is **NOT READY**. Technical tests passing is not Stage B authorization. Current state: governance `OPEN` / `UNAUTHORIZED` / `NOT_STARTED`, topology `PROPOSED`, Research Owner `ACCEPTED_IN_CONVERSATION` only, five roles `UNASSIGNED`, zero appointments, validator errors `E-TOPOLOGY-UNAPPROVED` and `E-APPOINTMENT-MISSING`, recruitment and field validation hardcoded `NO`, and storage/ACL/backup/consent safeguards unconfigured. Three register blockers remain unresolved and every decision boundary is UNDECIDED. No severity was downgraded, no decision was invented or closed, and no numeric window or revocation policy was selected here.
