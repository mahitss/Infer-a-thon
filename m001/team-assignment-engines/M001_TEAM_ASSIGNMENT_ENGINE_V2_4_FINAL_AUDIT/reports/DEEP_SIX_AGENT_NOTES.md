# M001-TEAM-014 — Deep Independent Verification of the Six V2.4 Findings

**Auditor:** independent subagent (no trust in V2.4 reports, tests, canaries or mutation claims)
**Date:** 2026-11-29
**Findings under audit:** EVID-03, EVID-06, ID-02, ID-07, D-04, D-05
**Canonical baseline:** `M001_TEAM_ASSIGNMENT_ENGINE_V2_3_FINAL_AUDIT/M001_COMPLETE_RESIDUAL_RISK_REGISTER.json`
**Machine-readable evidence:** `tests/results/deep_six_finding_results.json`

Paths in this note are relative or redacted: `[AUDIT_ROOT]` = this audit workspace, `[V24_ROOT]` = the read-only V2.4 source workspace, `[V23_FINAL_AUDIT_ROOT]` = the read-only V2.3 final audit. Local account names and personal profile paths are `[REDACTED]`.

---

## 1. Scope, boundaries and method

I worked only in `[AUDIT_ROOT]`. I wrote only the two declared outputs. I did **not** write to V1, V2, V2_1, V2_2, V2_3, V2_4, any prior audit, or Git. Every Python invocation used `PYTHONDONTWRITEBYTECODE=1`. No installs and no network access were used.

Method:

1. Read the canonical residual register (34 rows, dated 2026-11-28; nine rows listed as `blocks_stage_b=true`) and mapped each of the six findings to its register rows without altering any severity or status.
2. Imported the V2.4 validator from `[V24_ROOT]/engine/validator.py` with `importlib.util.spec_from_file_location` (module name `v24_validator_independent_M001_014`). I did not import or execute the V2.4 test suite, canaries or mutation harness.
3. Loaded V2.4 policy and schema from their read-only paths through the engine's own duplicate-key-rejecting loader, and loaded V2.4 fixtures the same way.
4. For every case: `copy.deepcopy` of a V2.4 fixture (or of `valid_four_person.json` for auditor-authored cases), in-memory mutation, `validate_state`, then capture of stable codes, all issues, dimension states and `stage_b_role_ready`. A snapshot taken after mutation but before validation was compared with the post-validation object to test input immutability. Each case was then re-run on a fresh deep copy and the full `to_dict()` compared for determinism.
5. Added 41 auditor-authored cases in addition to 33 V2.4 fixture cases and one control (74 cases total).

**Classification legend:** `reproduced-secure` = expected accept/reject with the expected codes and no bypass; `defect` = observed bypass or false rejection contrary to the stated contract; `inconclusive` = observation does not decide; `not-applicable` = explicitly outside the documented V2.4 contract.

### Exact commands executed

```powershell
PYTHONDONTWRITEBYTECODE=1
$py = @' ... auditor harness (ASCII-only Python) ... '@
$py | python -
```

```powershell
PYTHONDONTWRITEBYTECODE=1
$py = @' ... focused six-edge-case probe ... '@
$py | python -
```

```powershell
PYTHONDONTWRITEBYTECODE=1
python -c "import jsonschema; print(jsonschema.__version__)"   # 4.26.0 (DeprecationWarning only)
```

```powershell
Get-ChildItem -Recurse -File [V24_ROOT] | Where-Object { $_.FullName -notlike '*\mutants\*' }
```

```text
Read of [V23_FINAL_AUDIT_ROOT]/M001_COMPLETE_RESIDUAL_RISK_REGISTER.json
Read of [V24_ROOT]/M001_{EVID03,EVID06,ID02,ID07,D04,D05}_*.md
Read of [V24_ROOT]/engine/validator.py, policy/role_constraints.json,
       schemas/team_assignment.schema.json, build_v24_fixtures.py, cli/validate.py
```

The initial single-line here-string harness exceeded the Windows PowerShell command-line limit; the identical harness was then written as a temporary file under `[AUDIT_ROOT]/analysis/`, executed, and removed. No temporary file remains in any workspace.

---

## 2. Canonical register traceability

| Finding | Register rows (original severity / current status / blocks Stage B) |
|---|---|
| EVID-03 | `N-07` MEDIUM / open_pending_human_decision / yes; `S-02` MEDIUM / open_pending_human_decision / no; `CORPUS-EVID-03` MEDIUM / open_pending_human_decision / yes |
| EVID-06 | `N-09` MEDIUM / open_pending_human_decision / yes; `CORPUS-EVID-06` MEDIUM / open_pending_human_decision / yes |
| ID-02 | `N-13` MEDIUM / open_pending_human_decision / yes; `CORPUS-ID-02` MEDIUM / open_pending_human_decision / yes |
| ID-07 | `N-13` MEDIUM / open_pending_human_decision / yes; `CORPUS-ID-07` MEDIUM / open_pending_human_decision / yes |
| D-04 | `D-02` MEDIUM / verified_closed_v23 / no (extension of the "non-base Unicode satisfies meaningful_text" family) |
| D-05 | `N-08` MEDIUM / verified_closed_v23 / no; `D-03` MEDIUM / verified_closed_v23 / no (relabelling/reuse boundary) |

The register's own highest-priority note (`N-13` / `CORPUS-ID-07`) is retained verbatim; nothing here downgrades it.

---

## 3. Source-byte integrity and static checks

- All **218** files listed in `[V24_ROOT]/SHA256_MANIFEST.json` were hashed from actual bytes with SHA-256 and compared with the recorded digests: **0 mismatches**. Key files: `engine/validator.py` = `8D9B74D1…C31BA`, `policy/role_constraints.json` = `599A09C6…BAE7`, `schemas/team_assignment.schema.json` = `EA3B50DD…21313`, `tests/fixtures/valid_four_person.json` = `43FA0E2D…0DF0`.
- `source_digest()` produced the identical digest on three consecutive calls (`9D02D4C3…0FB89`), matching `hashlib.sha256(content.encode('utf-8')).hexdigest().upper()` — deterministic hashing confirmed.
- Static scan of `engine/validator.py` for `getmtime`, `st_mtime`, `os.stat`, `.stat()`: **0 hits**. No filesystem modification time is used as an authoring fact; event time is `source.authored_at` only.
- `unicodedata.category` of the four D-04 code points U+115F, U+1160, U+3164, U+FFA0 is `Lo` in each case — confirming why the targeted glyphless exclusion is needed.
- Input immutability held for all 73 cases that returned a result; the one exception case (`E03-A03`) raised before the post-validation snapshot comparison. Deterministic second runs were identical for all 73 completed cases.

---

## 4. Results at a glance

| Finding | Verdict | Secure / Defect / N-A | Key evidence |
|---|---|---|---|
| EVID-03 | **DEFECT-FOUND** | 9 / 2 / 0 | Source recomputation, substitution, stale and copied hashes all blocked; dangling `source_ref` bypass and unhandled surrogate encode exception found |
| EVID-06 | **DEFECT-FOUND** | 9 / 1 / 2 | Time separation and ordering verified; equivalent instant in mixed offsets falsely rejected |
| ID-02 | **REPRODUCED-SECURE** | 9 / 0 / 1 | NFC/NFD, NFKC/casefold, zero-width, ligature, BOM collisions blocked without rewriting; confusable policy explicitly out of scope |
| ID-07 | **DEFECT-FOUND** | 10 / 2 / 0 | Alias binding, conflict, takeover and unverified cases blocked; combination-review evidence subject is not alias-resolved |
| D-04 | **REPRODUCED-SECURE** | 15 / 0 / 0 | Four fillers rejected standalone, retained in meaningful text; Indic/RTL/NFC/NFD/ZWJ all preserved |
| D-05 | **DEFECT-FOUND** | 7 / 5 / 0 | Same-source clone blocked; identical bytes under a new source id, cycles, self-reference and contradictory provenance pass |

Totals: **74 cases — 61 reproduced-secure, 10 defect, 0 inconclusive, 3 not-applicable**. All 10 defect classifications are backed by a concrete observation with `stage_b_role_ready` and stable codes (or an exception), recorded in the JSON.

---

## 5. Finding-by-finding evidence

### 5.1 EVID-03 — source hash integrity

V2.4 fixture mutations (in-memory deep copies): stale evidence hash (`E03-F01` → `E-SOURCE-HASH-MISMATCH`), hash copied from another source (`E03-F02` → same), tampered source bytes (`E03-F03` → `E-SOURCE-HASH-INVALID`), source substitution (`E03-F04` → `E-SOURCE-HASH-MISMATCH` + `E-EVIDENCE-CLONE`), unknown source (`E03-F05` → `E-SOURCE-UNKNOWN`), consistent source (`E03-F06` → clean pass). All `reproduced-secure`.

Auditor-authored:
- `E03-A01` — source **and** evidence both changed to `'0'*64`: still blocked with `E-SOURCE-HASH-INVALID`. This is the important control: the engine recomputes from source bytes rather than trusting agreement between two fields. `reproduced-secure`.
- `E03-A02` — lowercase hex digest accepted deterministically via `expected.upper()`. `reproduced-secure`.
- `E03-A04` — a second source declaring another source's digest with different bytes: `E-SOURCE-HASH-INVALID`. `reproduced-secure`.
- `E03-A05` — `source_id` removed, `source_ref` fallback works; clean pass. `reproduced-secure`.
- `E03-A03` — lone surrogate in `source.content` raises `UnicodeEncodeError` at `source_digest` (`validator.py:110`). **defect** (`NEW-EVID03-01`).
- `E03-A06` — `source_ref='src-AUDITOR-DOES-NOT-EXIST'` with a valid `source_id` passes clean. **defect** (`NEW-EVID03-02`).

Duplicate source ids: not constructible in the state model (JSON object keys are unique) and the engine loader rejects repeated JSON keys anywhere (`load_json_strict` → `no_dupes` / `E-DUPLICATE-JSON-KEY`). No separate duplicate-source-id bypass exists beyond the two above.

### 5.2 EVID-06 — event / acquisition / recording time

Verified secure: acquisition before authoring (`E06-F01`), recording before acquisition (`E06-F02`) → `E-EVIDENCE-STALE`; missing timestamps (`E06-F03`) → `E-EVIDENCE-TIMESTAMP-MISSING`; naive timestamp (`E06-F04`) → `E-EVIDENCE-TIMESTAMP-MISSING` + `E-TIMESTAMP-INVALID`; timestamp/acquisition mismatch (`E06-F06`) → `E-EVIDENCE-TIMESTAMP-MISMATCH`; combination decision before evidence acquisition (`E06-F07`) → `E-EVIDENCE-STALE`; equivalent offset written consistently (`E06-F05`) and valid chronology (`E06-F08`) → clean pass.

Auditor-authored:
- `E06-A04` — `authored == acquired == recorded` boundary equality passes. `reproduced-secure`.
- `E06-A01` (internally consistent 2099) and `E06-A02` (internally consistent 1999) both pass cleanly. **`not-applicable`**: V2.4 deliberately does not invent an absolute freshness window; register rows `N-10`/`CORPUS-ST-02` record this as a human decision. This evidence confirms the absence of an invented window rather than a defect.
- `E06-A03` — `timestamp=2026-11-27T00:00:00+00:00` and `acquired_at=2026-11-27T05:30:00+05:30` are the same instant, yet `E-EVIDENCE-TIMESTAMP-MISMATCH` is emitted by the raw string comparison at `validator.py:574`. **defect** (`NEW-EVID06-01`).

No filesystem mtime is consulted (static scan: 0 hits). No timestamp is rewritten; input immutability held.

### 5.3 ID-02 — Unicode identity collision detection

Secure: NFC/NFD (`I02-F01`), fullwidth compatibility (`I02-F02`), case variant (`I02-F03`), zero-width variant (`I02-F04`) all emit `E-CANDIDATE-IDENTITY-COLLISION`; valid CJK (`I02-F05`) passes. Auditor additions: NFKC ligature `ﬁ`/`fi` (`I02-A01`), ZWJ-appended ref (`I02-A02`), BOM-appended ref (`I02-A03`) all block; similar-but-distinct `C-P1X` (`I02-A04`) passes with no false positive. Input refs were never normalised or merged in any case; collisions are detection-only and distinct from human identity resolution, which is the job of the ID-07 alias registry.

`I02-F06` (Cyrillic/Latin confusable) passes clean and is classified **`not-applicable`**: the six finding documents and the residual register explicitly leave full confusable mapping to a governance decision, and the engine does not silently merge such refs. No severity was downgraded.

### 5.4 ID-07 — explicit alias resolution

Secure: valid verified alias (`I07-F01`) passes; conflicting mapping (`I07-F02`), unverified alias (`I07-F03`), alias split without exact combination approval (`I07-F04`, `E-COMBINATION-APPROVAL-MISSING`), unknown alias (`I07-F05`) all block. Auditor additions: wrong evidence type (`I07-A01`), wrong evidence subject (`I07-A02`), inactive alias (`I07-A03`), alias retargeted away from its evidence (`I07-A04`), and a takeover attempt with retargeted evidence (`I07-A05`) all block — confirming that alias changes cannot silently transfer evidence. Alias resolution was observed consistently in role records, appointment records, approval grouping and `by_candidate` grouping.

Defects:
- `I07-A06` — with a verified alias used by the combination approval, evidence whose subject is the **canonical** ref is rejected with `E-EVIDENCE-SUBJECT`. The documented claim (all evidence refs resolve through the alias map) is not true for combination review because `validator.py:754-755` builds the subject from the raw `ca['candidate_ref']`.
- `I07-A07` — the same state with evidence subject written as the **alias** ref passes clean. The two cases together show inconsistent, non-canonical binding (`NEW-ID07-01`).

No identity is inferred from similar names; only explicit, evidence-backed canonical candidates are accepted.

### 5.5 D-04 — glyphless Hangul and legitimate script content

All four standalone fillers in `approval.basis` (`D04-F01..F04`) and in escalation contact (`D04-F07`) block with `E-DECISION-EVIDENCE-EMPTY` / `E-ESCALATION-CONTACT`. Meaningful Hangul (`D04-F06`), filler-plus-text (`D04-F05`) and auditor cases `D04-A01` (all four fillers in contact), `D04-A02` (fillers in rationale) behave as expected. Legitimate content retained with clean passes: Devanagari conjunct with virama (`D04-A03`), Arabic RTL with diacritic (`D04-A04`), NFC (`D04-A05`) and NFD (`D04-A06`) accented Latin, ZWJ emoji (`D04-A07`), filler plus meaningful contact (`D04-A08`). No script is rejected wholesale and no input is trimmed, normalised or rewritten. **No new defect found.**

### 5.6 D-05 — evidence clone / provenance detection

Secure: V2.4 relabel clone (`D05-F01`) and an auditor clone with every contextual field changed (`D05-A01`) both emit `E-EVIDENCE-CLONE`; explicit `derived_from` (`D05-F02`), genuinely different source with similar labels (`D05-F03`, `D05-A03`) and the distinct baseline (`D05-F04`) pass; missing parent (`D05-A04`) emits `E-EVIDENCE-DERIVED-UNKNOWN`.

Defects (all pass with `stage_b_role_ready=true`, zero issues):
- `D05-A02` — identical source **bytes** registered under a new `source_id`, new evidence id and new subject. Clone detection keys on `(source_id, content_hash)`, so renaming the source id defeats it. This is the most significant new finding (`NEW-D05-01`, MEDIUM).
- `D05-A05` — A→B→A `derived_from` cycle; `D05-A06` — self-reference; `D05-A07` — derived record with an unrelated source; `D05-A08` — `PRODUCT_OWNER_APPROVAL` derived from `COMBINATION_REVIEW`. Membership-only checking at `validator.py:577-580` accepts all four (`NEW-D05-02`, LOW).

Deterministic re-runs and explainable, sorted issue lists were confirmed in every completed case.

---

## 6. New defects

| ID | Finding | Severity | Source line(s) | Evidence | Summary |
|---|---|---|---|---|---|
| `NEW-D05-01` | D-05 | **MEDIUM** | `engine/validator.py:559-564` (`source_key = (source_id, content_hash)` and the `E-EVIDENCE-CLONE` guard) | `D05-A02` | Identical source bytes under a new `source_id` evade clone detection and can be re-attributed to another subject/appointment/candidate/role. Recommendation: key clone detection on the content digest (invariant to source-id renaming) while keeping `derived_from` as the explicit multi-association escape hatch. |
| `NEW-D05-02` | D-05 | LOW | `engine/validator.py:577-580` (`derived_from` membership-only check) | `D05-A05`, `D05-A06`, `D05-A07`, `D05-A08` | Cycles, self-reference, unrelated parent source and contradictory parent type all pass. Recommendation: reject self-reference, detect cycles, and require source/type compatibility with the parent. |
| `NEW-ID07-01` | ID-07 | LOW | `engine/validator.py:754-755` (combination-review subject built from raw `ca['candidate_ref']`) | `I07-A06`, `I07-A07` | Canonical-subject evidence is falsely rejected while alias-subject evidence is accepted. Recommendation: resolve the subject through `resolve_identity(..., aliases)`. |
| `NEW-EVID03-01` | EVID-03 | LOW | `engine/validator.py:108-110` (`content.encode('utf-8')`), called at line 404 | `E03-A03` | Unpaired surrogate raises `UnicodeEncodeError` instead of a structured `E-SOURCE-*` issue; the CLI catches it only incidentally via `ValueError` and emits a non-conforming code. Recommendation: reject unpaired surrogates and emit a stable issue code. |
| `NEW-EVID03-02` | EVID-03 | LOW | `engine/validator.py:550-551` (`source_id` precedence; `source_ref` not checked when valid) | `E03-A06` | Dangling `source_ref` coexists with a valid `source_id` undetected. Recommendation: validate both fields or document and enforce precedence. |
| `NEW-EVID06-01` | EVID-06 | LOW | `engine/validator.py:574-576` (raw string equality) | `E06-A03` | Equivalent instants with different offsets are falsely rejected, inconsistent with the aware-datetime ordering at line 571. Recommendation: compare `parse_timestamp(timestamp) == parse_timestamp(acquired_at)`. |

Severity rationale: `NEW-D05-01` crosses the evidence-attribution boundary that D-05 claims to close, so MEDIUM. The other five fail closed or cause false rejection / diagnostic instability rather than false authorisation, so LOW. No new defect was assigned HIGH or CRITICAL, and no canonical severity was changed.

---

## 7. Governance interpretation

Every canonical V2.4 fixture reproduction is secure: the six originally demonstrated attacks are blocked with stable codes in this independent run. That confirms the technical patches work for their published cases. It does **not** establish closure of the register rows:

- `N-07`/`CORPUS-EVID-03`, `N-09`/`CORPUS-EVID-06`, `N-13`/`CORPUS-ID-02` and `CORPUS-ID-07` remain `blocks_stage_b=true` in the canonical register; V2.4 changed code but the register was read-only and unchanged.
- `N-10` (freshness windows) and `N-14` (revocation/history) remain human decisions. The 2099/1999 cases here confirm no freshness window was invented — that is correct behaviour, not a fix for `N-10`.
- The confusable half of `N-13` remains explicitly unresolved; this audit confirms it stays undetected and un-merged.
- `NEW-D05-01` in particular means D-05's protection is incomplete for the relabelling boundary that `N-08`/`D-03` notes sit outside the canonical case.

**Bottom line:** canonical reproductions reproduced-secure; four of six findings also have auditor-found defects (one MEDIUM, three LOW families), and two findings are clean. Technical remediation is not equivalent to Stage B readiness.

---

## 8. Redaction and integrity statement

All local account names and personal profile path components are redacted; only relative paths and `[V24_ROOT]` / `[V23_FINAL_AUDIT_ROOT]` / `[AUDIT_ROOT]` aliases appear. Only `tests/results/deep_six_finding_results.json` and `reports/DEEP_SIX_AGENT_NOTES.md` remain as written outputs. No source workspace, prior audit, manifest, fixture file or Git reference was modified.
