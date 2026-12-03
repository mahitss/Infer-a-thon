# M001-TEAM-016 — Independent Verification of NEW-D05-01

**Focus:** NEW-D05-01 (source content identity, duplicate-content detection, clone integrity, attribution enforcement)
**Date:** 2026-11-29
**Auditor:** independent subagent
**Machine-readable evidence:** `tests/results/identity_reproduction.json`
**Harness:** `tests/identity_audit_harness.py`; disposable copies: `tests/disposable_v24`, `tests/disposable_v25`

## 1. Boundaries and method

- All execution used read-only source trees for V2.4/V2.5. Executable copies were made **only** inside this audit workspace.
- `PYTHONDONTWRITEBYTECODE=1` for every Python invocation; no installs, no network, no Git operations, no writes to V1–V2.5 or prior audits.
- Personal Windows paths are redacted as `[REDACTED]` below and inside the JSON output.
- I did **not** trust the V2.5 remediation report. The original attack was reconstructed from the V2.4 canonical finding (`M001_D05_CLONE_VERIFICATION.md`, `M001_FINAL_DEFECT_REGISTER.json`, `engine/validator.py:559-564`) and re-implemented independently. V2.5 fixtures were treated as untrusted inputs whose behaviour was re-measured.

## 2. Exact commands (all run from this workspace unless noted)

```
# Disposable copies (PowerShell), read-only sources:
$ws  = [REDACTED]\M001_TEAM_ASSIGNMENT_ENGINE_V2_5_FINAL_AUDIT
$v24 = [REDACTED]\M001_TEAM_ASSIGNMENT_ENGINE_V2_4
$v25 = [REDACTED]\M001_TEAM_ASSIGNMENT_ENGINE_V2_5
# for each of v24,v25: Copy-Item -Recurse engine, policy, schemas, tests -> $ws\tests\disposable_vXX
# (remove __pycache__ and mutants; later also copy state/ and cli/ into disposable_v25)

$env:PYTHONDONTWRITEBYTECODE="1"; python tests/identity_audit_harness.py

# inside tests/disposable_v25:
$env:PYTHONDONTWRITEBYTECODE="1"; python -m pytest -q tests/regression tests/adversarial
$env:PYTHONDONTWRITEBYTECODE="1"; python tests/mutation/mutation_harness_v25.py

# in-memory single-point-failure probe (no extra files):
# replace source_registry_check line 423 condition with "if False and ..." in exec'd source text,
# then validate v25_same_bytes_new_source_same_candidate.json and
# v25_same_bytes_new_source_other_candidate.json.
```

First pytest attempt returned `1 failed, 152 passed`; the failure (`test_current_exit_one`, exit 2 instead of 1) was an artifact of my disposable copy not yet containing `state/current_assignment_state.json`. After copying `state/`, the result was **153 passed, 1 warning**. Mutation harness: baseline exit 0, **2/2 mutants detected**.

## 3. Source inspection (V2.5, read directly)

| Concern | Location | Finding |
|---|---|---|
| Content digest | `engine/validator.py:108-110` | `source_digest()` = `SHA256(content.encode('utf-8')).hexdigest().upper()`; computed internally from actual bytes. |
| Registry verification | `engine/validator.py:390-434` | Recomputes digest; `E-SOURCE-HASH-INVALID` on mismatch/unencodable; `E-SOURCE-ID-MISMATCH` on id/key disagreement; `content_index` maps digest → first source id; second id with same digest ⇒ `E-SOURCE-CONTENT-DUPLICATE`; different `authored_at` ⇒ `E-SOURCE-REUSE-REQUIRES-REVIEW`. |
| Attribution | `engine/validator.py:437-460` | Binds digest to `(candidate, role)` derived from `subject` and `role`; mismatches ⇒ `E-SOURCE-ATTRIBUTION-MISMATCH`. **Reads `rec.get('source_id')` only** — evidence using `source_ref` alone is skipped by this check. |
| Derived lineage | `engine/validator.py:463-489` | Self-reference and cycles ⇒ `E-EVIDENCE-DERIVED-CYCLE`; parent not `VERIFIED` ⇒ `E-EVIDENCE-DERIVED-UNVERIFIED`. Does **not** compare parent candidate/role/evidence type or revocation. |
| Clone guard | `engine/validator.py:627-641` | Still keys `seen_sources` on `(source_id, content_hash)` — the exact mutable key identified in the V2.4 root cause. The original attack is now stopped by duplicate-content detection plus attribution enforcement, **not** by a change to this key. |
| Stage B | `engine/validator.py:892-895` | `stage_b_role_ready` requires all dimensions PASS **and `not issues`**, so directly appended source issues still block. |
| Schema | `schemas/team_assignment.schema.json:57-89` | `source_id` is optional on evidence; `source_ref` is required. `derived_from` is an allowed nullable string. No schema-level content-identity constraint. |
| CLI | `cli/validate.py:26-58` | Exit 0 when ready, 1 when invalid, 2 for input errors; stdout is deterministic JSON/text, stderr empty on validation paths. |

## 4. Reproduction and classification

### 4.1 Original exploit (independently reconstructed)

V2.4 disposable copy: original source `src-e-po-C-P1-RESEARCH_OWNER`; second id `src-new-alias` with **byte-identical content** and matching digest; cloned evidence `e-clone-repro` with new evidence id, `subject/role/appointment_ref` changed to `C-P2:MODERATOR`; normal `validate_state`.

**V2.4 result (case A00):** `stage_b_role_ready=True`, `blocking_errors=0`, `codes=[]`. The historical MEDIUM defect is reproduced exactly as the canonical finding describes. Classification: `defect` — **expected pre-patch behaviour on V2.4, not a V2.5 finding**.

**V2.5 equivalent (case A01):** `stage_b_role_ready=False`, `blocking_errors=2`, codes `E-SOURCE-CONTENT-DUPLICATE` + `E-SOURCE-ATTRIBUTION-MISMATCH`. Classification: `reproduced-secure`.

### 4.2 Per-case classifications

Counts over V2.5 verification cases: **32 reproduced-secure, 5 inconclusive, 0 defect**. Plus one expected V2.4 historical defect reproduction.

| Case | Check | Result | Classification |
|---|---|---|---|
| C00/C01 | Baseline controls V2.4 / V2.5 | ready=True, no issues | reproduced-secure |
| C02 | `source_digest` = SHA-256 bytes, deterministic, changes with content | pass | reproduced-secure |
| A00 | Original exploit on V2.4 | ready=True, 0 issues | defect (expected, V2.4 only) |
| A01 | Same attack on V2.5 | blocked: duplicate + attribution mismatch | reproduced-secure |
| F01 | Stale caller digest | `E-SOURCE-HASH-INVALID`, `E-SOURCE-HASH-MISMATCH` | reproduced-secure |
| F02 | Evidence hash wrong | `E-SOURCE-HASH-MISMATCH` | reproduced-secure |
| F03 | Source bytes modified | `E-SOURCE-HASH-INVALID` | reproduced-secure |
| F04 | Identical bytes, new id, same candidate | `E-SOURCE-CONTENT-DUPLICATE` | reproduced-secure |
| F05 | Identical bytes, new id, other candidate | duplicate + attribution mismatch | reproduced-secure |
| F06 | Changed subject | `E-SOURCE-CONTENT-DUPLICATE` | reproduced-secure |
| F07 | Changed appointment | duplicate + `E-EVIDENCE-APPOINTMENT-REF-INVALID` | reproduced-secure |
| F08 | Changed role | duplicate + appointment-ref + attribution mismatch | reproduced-secure |
| F09 | Modified acquisition metadata | duplicate + `E-SOURCE-REUSE-REQUIRES-REVIEW` | reproduced-secure |
| F10 | Modified recording metadata | stale + duplicate | reproduced-secure |
| F11 | Different provenance, unreviewed reuse | duplicate + reuse-requires-review | reproduced-secure |
| F12 | Evidence clone, new evidence id | `E-EVIDENCE-CLONE` + attribution mismatch | reproduced-secure |
| F13 | Unapproved shared source, relabelled | `E-EVIDENCE-CLONE` + attribution mismatch | reproduced-secure |
| F14 | Missing canonical source | `E-SOURCE-UNKNOWN` | reproduced-secure |
| F15 | Unverified derived parent | `E-EVIDENCE-DERIVED-UNVERIFIED` | reproduced-secure |
| F16 | Cyclic lineage | `E-EVIDENCE-DERIVED-CYCLE` | reproduced-secure |
| F17 | Explicit `derived_from` legitimate reuse | ready=True, 0 issues | reproduced-secure |
| F18/F19 | Legacy V2.4 clone / clone with `derived_from` | blocked / accepted respectively | reproduced-secure |
| F20/F21 | Genuinely different bytes with same labels / distinct evidence | ready=True, 0 issues | reproduced-secure |
| P00 | Auditor-authored similar-but-different bytes, recomputed digest | ready=True, 0 issues — **no blanket ban** | reproduced-secure |
| P01 | Attacker omits `source_id`, uses `source_ref` only | `E-SOURCE-CONTENT-DUPLICATE` | reproduced-secure |
| P02 | Clone via `source_ref` only, same source | `E-EVIDENCE-CLONE` | reproduced-secure |
| P03 | `derived_from` parent of another candidate | ready=True, 0 issues | inconclusive (see 5.1) |
| P04 | `derived_from` revoked parent | blocked: `E-EVIDENCE-DUPLICATE`, `E-EVIDENCE-REVOKED` | inconclusive (see 5.2) |
| P05 | Determinism, three identical sources, repeated run | identical codes; 3 duplicate issues | reproduced-secure |
| P06 | Lowercase declared digest | `E-SOURCE-HASH-MISMATCH` | inconclusive (see 5.3) |
| P07 | Surrogate-containing source content | structured `E-SOURCE-CONTENT` (no exception) | reproduced-secure |
| P08 | `derived_from` unrelated parent | blocked by `E-EVIDENCE-DUPLICATE` | inconclusive (see 5.4) |
| P09 | `derived_from` parent of incompatible evidence type | ready=True, 0 issues | inconclusive (see 5.5) |
| P10 | Missing derived parent | `E-EVIDENCE-DERIVED-UNKNOWN` | reproduced-secure |
| C03 | CLI exit codes 0 (valid) / 1 (invalid), empty stderr | pass | reproduced-secure |

Concurrency was not separately executed: the validator is single-threaded and has no concurrent registration surface. The V2.5 case 14 is explicitly **not-applicable** and is not counted as a pass.

## 5. Inconclusive cases and retained residuals — no NEW defect

1. **P03 — cross-candidate `derived_from` (policy ambiguity).** A child evidence record declaring `derived_from` against a VERIFIED parent was re-attributed to another candidate and accepted with zero issues. I do **not** classify this as a NEW-D05-01 defect: `derived_from` is the documented multi-association escape hatch in both `M001_NEW_D05_01_ROOT_CAUSE.md` and `M001_CROSS_CANDIDATE_ATTRIBUTION_TESTS.md` (case 9), and `check_source_attribution` deliberately skips derived records (`validator.py:442`). However, `M001_DUPLICATE_CONTENT_AND_REUSE_POLICY.md` also says V2.5 "fails closed on cross-candidate reuse and records the unresolved decision", which creates an ambiguity. Recommend the Product Owner record whether derived reuse may cross candidate boundaries. Source lines: `validator.py:437-460`, `463-489`.
2. **P04 — revoked parent.** Blocked, so no bypass; but the block comes from `E-EVIDENCE-REVOKED`/duplicate checks rather than lineage validation. N-14 revocation semantics remain an UNDECIDED Product Owner decision from V2.4.
3. **P06 — lowercase declared digest.** `source_registry_check` normalises with `.upper()` (`validator.py:416`) and therefore accepts a lowercase source digest, but the evidence/source cross-check at `validator.py:633` is a strict string comparison, producing `E-SOURCE-HASH-MISMATCH`. This is a LOW robustness inconsistency that **fails closed** (no bypass, no re-attribution); not a security defect.
4. **P08 — unrelated parent.** The probe was blocked by `E-EVIDENCE-DUPLICATE` because the child's six-field signature matched the parent, so the lineage-compatibility property could not be isolated. P09 isolates it instead.
5. **P09 — incompatible parent evidence type.** `CANDIDATE_ACCEPTANCE` derived from `PRODUCT_OWNER_APPROVAL` was accepted with zero issues. This belongs to the V2.4 LOW residual family ("unrelated parent sources and incompatible parent evidence types are accepted", `M001_FINAL_DEFECT_REGISTER.json:98-104`), which V2.5's remediation never claimed to fix (it claims only unverified parents and cycles). **Retained residual, not introduced by V2.5.** Source lines: `validator.py:463-489`.

V2.4 LOW residuals (`NEW-D05-02` cycles/self-reference) are addressed: F15/F16/P10 confirm unverified, cyclic and missing parents are now blocked. N-10/N-13/N-14 remain UNDECIDED; no severity was downgraded and no unrelated finding was closed.

## 6. Defence-in-depth observation

The clone guard at `validator.py:636` still keys on the mutable `(source_id, content_hash)`. With duplicate-content detection disabled in-memory, the cross-candidate attack A01 is still blocked by `E-SOURCE-ATTRIBUTION-MISMATCH`, but the same-candidate duplicate F04 passes with zero issues. Therefore:

- cross-candidate NEW-D05-01 has two independent controls (duplicate-content detection **and** attribution enforcement);
- same-candidate duplicate content relies on a single control (`E-SOURCE-CONTENT-DUPLICATE`).

Neither is a bypass in the shipped V2.5 build. This is recorded so a future refactor does not remove the remaining control.

## 7. Conclusion

**NEW-D05-01 is independently verified as remediated in V2.5.** The original exploit reproduces on V2.4 (ready=True, zero issues) and is deterministically rejected on V2.5 with stable codes `E-SOURCE-CONTENT-DUPLICATE` and `E-SOURCE-ATTRIBUTION-MISMATCH`. Digest computation, caller-digest distrust, stale/substituted/modified-byte rejection, second-id rejection, attribution across candidate/subject/appointment/role, clone-with-new-id, legitimate `derived_from` reuse, missing/unverified/cyclic parents, unreviewed reuse, and absence of a blanket ban on similar content were all exercised directly. No NEW defect was found. One policy ambiguity (P03) and one retained LOW residual (P09) are referred to the Product Owner; neither invalidates the NEW-D05-01 remediation verdict.
