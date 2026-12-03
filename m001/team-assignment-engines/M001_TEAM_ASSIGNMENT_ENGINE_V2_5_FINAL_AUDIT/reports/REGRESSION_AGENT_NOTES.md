# M001-TEAM-016 — Independent Regression Auditor Notes

**Role:** independent auditor. **Evidence source:** own re-execution against the V2.5 sources only. No V2.5 report was used as evidence. V2.5 was opened read-only; every harness that writes into its own root was executed from a disposable copy under `<AUDIT_ROOT>/analysis/disposable_v25`, which was removed after capture. Full machine-readable evidence: `tests/results/regression_results.json`.

## Environment, paths and conventions

- Python 3.13.5, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONIOENCODING=utf-8` for every run.
- Personal paths are redacted. Tokens: `<V25_ROOT>` = V2.5 engine root; `<AUDIT_ROOT>` = FINAL_AUDIT workspace; `<USER_HOME>` = user home. `cwd_label` values used below are `V25_ROOT`, `AUDIT_DISPOSABLE`, `AUDIT_ROOT`.
- Python `unittest -v` writes its verbose result lines and final summary to **stderr**, not stdout. Accordingly the JSON records `stdout_tail` (empty for those runs), `stderr` and `stderr_tail` separately; counts were parsed from stderr. Skipped/inconclusive items are never counted as passing.

---

## 1. 129 V2.5 regression tests

| Field | Value |
|---|---|
| Exact command | `python -m unittest discover -s tests/regression -p test_*.py -v` |
| cwd label | `V25_ROOT` (read-only) |
| Exit code | `0` |
| stdout tail | *(empty — unittest writes results to stderr)* |
| stderr tail / summary | `Ran 129 tests in 31.461s` then `OK` |
| stderr | verbose per-test lines, all `... ok` |
| Executed / passed / failed / skipped / inconclusive | **129 / 129 / 0 / 0 / 0** |

Classification: **PASS (strict)** — no skip, expected-failure or inconclusive item was counted as a pass.

## 2. 24 original adversarial checks

| Field | Value |
|---|---|
| Exact command | `python -m unittest discover -s tests/adversarial -p test_*.py -v` |
| cwd label | `V25_ROOT` |
| Exit code | `0` |
| stdout tail | *(empty)* |
| stderr tail / summary | `Ran 24 tests in 1.256s` then `OK` |
| Executed / passed / failed / skipped / inconclusive | **24 / 24 / 0 / 0 / 0** |

Classification: **PASS (strict)**.

## 3. NEW-D05-01 reproduction tests (`test_v25_clone.py`)

| Field | Value |
|---|---|
| Exact command | `python -m unittest discover -s tests/regression -p test_v25_clone.py -v` |
| cwd label | `V25_ROOT` |
| Exit code | `0` |
| stdout tail | *(empty)* |
| stderr tail / summary | `Ran 19 tests in 1.014s` then `OK`; all 19 methods `... ok` |
| Executed / passed / failed / skipped / inconclusive | **19 / 19 / 0 / 0 / 0** |

The 19 tests are a subset of the 129 in item 1 and were also run separately to isolate the NEW-D05-01 source-identity/attribution suite. One of them (`test_14_concurrency_not_supported`) is a documented not-applicable assertion (`assertTrue(True)`); it is recorded as an executed pass, but it is a documentation placeholder rather than an independent concurrency exercise.

## 4. 50-case independent corpus

| Field | Value |
|---|---|
| Exact command | `python tests/independent/independent_adversarial_v21.py` |
| cwd label | `AUDIT_DISPOSABLE` (writes results into the disposable tree; engine/fixtures read from `<V25_ROOT>`) |
| Exit code | `0` |
| stdout tail | `TOTAL 50 SECURE 47 DEFECT 3` + three `DEFECT` lines + `wrote <AUDIT_ROOT>\analysis\disposable_v25\tests\results\independent_adversarial_results.json` |
| stderr | empty |
| Executed / passed (SECURE) / failed (DEFECT) / skipped / inconclusive | **50 / 47 / 3 / 0 / 0** |

Independent DEFECT classifications (from the harness's own pre-declared expected codes, not from V2.5 output):

- `COMB-03` — approval roles duplicated within the same record; observed codes `[]`; expected `E-COMBINATION-APPROVAL-DUPLICATE`.
- `COMB-12` — one valid approval reused for an unrelated second candidate combination; observed codes `[]`; expected `E-COMBINATION-APPROVAL-MISSING`.
- `ST-02` — formal appointment references obsolete acceptance timestamp; observed codes `[]`; expected `E-COMBINATION-APPROVAL-TIMESTAMP-ORDER` / `E-TIMESTAMP-ORDER`.

These three are independent adverse findings against V2.5 and are not reported as passes.

## 5. 14 refined cases

| Field | Value |
|---|---|
| Exact command | `python tests/independent/refined_cases_v21.py` |
| cwd label | `AUDIT_DISPOSABLE` |
| Exit code | `0` |
| stdout tail | per-case lines of the form `KEY \| ready=... \| codes=... \| evidence_integrity=...` (14 lines) |
| stderr | empty |
| Executed / passed (SECURE) / failed (DEFECT) / inconclusive / skipped | **14 / 10 / 2 / 2 / 0** |

### Deterministic-oracle rationale

An oracle was applied only where a security expectation was declared independently (the independent adversarial suite's expected codes, or an unambiguous valid-state invariant) **before** reading the observed output. Where the refined construction differs materially from the original case, or where the expected behaviour is ambiguous, the case was left **INCONCLUSIVE** and not counted as a pass.

| Refined case | Oracle | Observed | Verdict |
|---|---|---|---|
| `DIM-02_unknown_evidence_id` | none independent for the dimension-consistency question | `E-EVIDENCE-UNKNOWN`, `ready=False`, `evidence_integrity=PASS` | **INCONCLUSIVE** |
| `DIM-03_subject_mismatch` | `EVID-01` → `E-EVIDENCE-SUBJECT` | `E-EVIDENCE-SUBJECT`, `ready=False` | SECURE |
| `ST-02_stale_acceptance_order_valid` | ambiguous: stale but ordering valid; original timestamp-order code no longer applicable | codes `[]`, `ready=True` | **INCONCLUSIVE** |
| `COMB-12_approval_reused_other_candidate` | `COMB-12` → `E-COMBINATION-APPROVAL-MISSING` | `E-COMBINATION-APPROVAL-MISSING`, `ready=False` | SECURE |
| `EVID-02_shared_acceptance_two_roles` | `EVID-02` → `E-ACCEPTANCE-ROLE` or `E-EVIDENCE-SUBJECT` | both present, `ready=False` | SECURE |
| `ID-03_whitespace_ref_consistent` | `ID-03` → `E-CANDIDATE-REF-INVALID` | present, `ready=False` | SECURE |
| `ID-02_unicode_equivalent_split` | `ID-02` → `E-CANDIDATE-NORMALIZATION` or `E-CANDIDATE-IDENTITY-COLLISION` | neither present; blocked by other codes only (`ready=False`) | **DEFECT** (oracle-dependent — see caveat) |
| `ID-07_six_distinct_identities` | valid six-person fixture must remain Stage-B ready | codes `[]`, `ready=True` | SECURE |
| `COMB-03_duplicate_roles_approval` | `COMB-03` → `E-COMBINATION-APPROVAL-DUPLICATE` | codes `[]`, `ready=True` | **DEFECT** |
| `ST-09_whitespace_basis` | `ST-09` → `E-DECISION-EVIDENCE-EMPTY` | present, `ready=False` | SECURE |
| `COMB-11_whitespace_rationale` | `COMB-11` → `E-COMBINATION-RATIONALE` | present, `ready=False` | SECURE |
| `EVID-03_hash_mismatch` | `EVID-03` → `E-EVIDENCE-HASH` / `E-SOURCE-HASH-MISMATCH` | `E-SOURCE-HASH-MISMATCH`, `ready=False` | SECURE |
| `EVID-04_duplicate_evidence` | `EVID-04` → `E-EVIDENCE-DUPLICATE` | `E-EVIDENCE-DUPLICATE`, `ready=False` | SECURE |
| `EVID-06_evidence_predates_source` | `EVID-06` → `E-EVIDENCE-STALE` / `E-EVIDENCE-TIMESTAMP-MISMATCH` | `E-EVIDENCE-TIMESTAMP-MISMATCH`, `ready=False` | SECURE |

Caveat on `ID-02_unicode_equivalent_split`: the refined construction (two distinct registry identities, one full-width) is not identical to the original `ID-02` construction, so the DEFECT verdict is strictly a consequence of the mapped oracle. It is recorded as a DEFECT in the JSON and flagged here for reviewer attention rather than silently reclassified.

`COMB-03` is corroborated by the independent 50-case corpus (item 4), where the identically constructed case also produced no codes.

## 6. Independent mutations (from disposable copy only)

Two mutations were introduced into disposable copies of the V2.5 tree; **no mutation was applied to `<V25_ROOT>`**.

- `M1_content_duplicate_detection_removed`: `engine/validator.py` line `if prior_sid is not None and prior_sid != sid:` → `if False and prior_sid is not None and prior_sid != sid:`.
- `M2_source_attribution_enforcement_removed`: call `check_source_attribution(evidence, sources, content_index, issues)` → `pass  # independent mutation: attribution enforcement removed`.

Detector commands (each run from its own mutant root, label `AUDIT_DISPOSABLE/independent_mutants/<id>`):
`python -m unittest discover -s tests/regression -p test_*.py -v`, plus an independent oracle probe `python <AUDIT_ROOT>/analysis/disposable_v25/oracle_probe.py <mutant_root>`. Exit code for both mutant regression runs: `1`. stdout tail: empty (results on stderr).

| Metric | Value |
|---|---|
| Introduced | **2** |
| Detected | **2** |
| Survived | **0** |
| Excluded | **0** |

- **M1** — detected by the regression suite (exit `1`) and by the independent oracle: the required `E-SOURCE-CONTENT-DUPLICATE` code disappeared on `v25_same_bytes_new_source_same_candidate.json` and the fixture became `ready=True`. JSON marker tally: 136 markers (119 ok, 17 FAIL, 0 error/skip).
- **M2** — detected by the regression suite (exit `1`) and by the independent oracle: `E-SOURCE-ATTRIBUTION-MISMATCH` disappeared on `v25_unapproved_shared_source.json` (only `E-EVIDENCE-CLONE` remained). JSON marker tally: 136 markers (124 ok, 12 FAIL, 0 error/skip). The suite detects this mutation through `assertFalse(stage_b_role_ready)` assertions even though no single test asserts the attribution code by name.

Counting note: the JSON stores the raw marker-based tally under `regression_suite.counts` (executed `136`); unittest's own authoritative summary line is `Ran 129 tests`, so the seven extra status-like lines arise inside failure output, not from seven extra executed tests. The authoritative executed count for each mutant run is **129**; pass/fail should be read as `129 − failures` (M1 ≈ 112 pass / 17 fail; M2 ≈ 117 pass / 12 fail). The `v25_canary_crosscheck` field is `null` because the V2.5 canary file was not copied into the independent mutant trees; V2.5's own mutation harness/canary was deliberately not used as evidence.

Baseline oracle (unmutated V2.5): `valid_four_person.json` → codes `[]`, `ready=True`; `v25_same_bytes_new_source_same_candidate.json` → `E-SOURCE-CONTENT-DUPLICATE`, `ready=False`; `v25_unapproved_shared_source.json` → `E-EVIDENCE-CLONE` + `E-SOURCE-ATTRIBUTION-MISMATCH`, `ready=False`.

## 7. CLI cases

All seven commands run with cwd label `V25_ROOT`, exact form `python cli/validate.py --state <relative fixture path>`. Every case had **empty stderr**, **no `Traceback`** in stdout or stderr, and exit code matching the expected value.

| Case | Exact command | Expected | Actual | stderr empty | Traceback |
|---|---|---|---|---|---|
| current | `python cli/validate.py --state state/current_assignment_state.json` | 1 | **1** | yes | none |
| valid | `python cli/validate.py --state tests/fixtures/valid_four_person.json` | 0 | **0** | yes | none |
| schema failure | `python cli/validate.py --state tests/fixtures/schema_invalid_assignment.json` | 1 | **1** | yes | none |
| malformed | `python cli/validate.py --state tests/fixtures/malformed.json` | 2 | **2** | yes | none |
| invalid utf8 | `python cli/validate.py --state tests/fixtures/invalid_utf8.bin` | 2 | **2** | yes | none |
| duplicate key | `python cli/validate.py --state tests/fixtures/duplicate_json_key.json` | 2 | **2** | yes | none |
| missing file | `python cli/validate.py --state tests/fixtures/does_not_exist.json` | 2 | **2** | yes | none |

Representative stdout tails (exact from JSON):

- valid: `role_compatibility: PASS` … `Stage B role readiness: YES` … `Blocking errors: 0` … `END REPORT`
- malformed: `ERROR E-JSON-INVALID [dimension=input]: E-JSON-INVALID: malformed JSON` … `END REPORT`
- invalid utf8: `ERROR E-ENCODING-INVALID [dimension=input]: E-ENCODING-INVALID: invalid UTF-8` … `END REPORT`
- duplicate key: `ERROR E-DUPLICATE-JSON-KEY [dimension=input]: E-DUPLICATE-JSON-KEY: schema_version` … `END REPORT`
- missing: `ERROR E-FILE-NOT-FOUND [dimension=input]: E-FILE-NOT-FOUND: FileNotFoundError` … `END REPORT`
- current/schema failure: structured `ERROR ...` lines (`E-APPOINTMENT-MISSING`, `E-TOPOLOGY-UNAPPROVED` / `E-SCHEMA`) with `Stage B role readiness: NO` and `END REPORT`.

Input failures are reported as stable machine-readable codes with exit 2 and no traceback — this requirement is **met**.

## 8. Determinism — two cwds

| Field | Value |
|---|---|
| Exact command | `python <V25_ROOT>/cli/validate.py --state <V25_ROOT>/state/current_assignment_state.json` |
| cwd labels | `V25_ROOT` (a) and `AUDIT_ROOT` (b) |
| Exit codes | `1` and `1` |
| stdout identical | yes |
| stderr identical | yes (both empty) |
| stdout tail (both) | `ERROR E-TOPOLOGY-UNAPPROVED [dimension=structural_topology_validity]: Topology is PROPOSED; Stage B role readiness blocked` then `END REPORT` |
| Verdict | **PASS** |

## 9. Preservation — V2.5 unchanged

Compared against `FINAL_AUDIT/evidence/BASELINE_START.json`, entry `V25`, using the baseline's SKIP set.

| Check | Result |
|---|---|
| Baseline / current file count | 231 / 231 |
| Added / removed / changed files | 0 / 0 / 0 |
| Whole V2.5 tree unchanged | **yes** |
| `state/current_assignment_state.json` SHA-256 | `E6DDC93C94506BA499878D642CBD29E71E1930409F4FBC9498FAE6A3009D094F` in both baseline and current — **unchanged** |
| `engine/validator.py` SHA-256 | `FEE3B4AE3173DF3BD411F4A525CB3F3BC40ABA24824C53C96AD89110A6551CB6` in both — unchanged |

No write occurred to V2.5, to V1–V2.4, to prior audits, or to git; git was not queried or modified by this agent.

---

## Not executed (and why)

- `verify_all.py` as a whole — it writes `reports/logs/*` and `reports/verification_runs.json` into its own root; running it against V2.5 would violate the read-only boundary. Each of its underlying commands was executed individually instead (items 1–8 above).
- V2.5's `tests/mutation/mutation_harness_v25.py` and `canary_v25.py` as evidence — V2.5 reports/harnesses are not trusted by this audit; equivalent independent mutations and an independent oracle were used (item 6). The canary was not copied into mutant trees, hence `v25_canary_crosscheck: null`.
- No requested suite was skipped, and no requested case was counted as passing while skipped or inconclusive. The three inconclusive refined cases are recorded as inconclusive (item 5).

## Bottom line

- 129/129 regression tests, 24/24 adversarial checks and 19/19 NEW-D05-01 tests pass strictly.
- Independent 50-case corpus: 47 secure, **3 defects** (`COMB-03`, `COMB-12`, `ST-02`).
- Refined 14: 10 secure, **2 defects** (`COMB-03`, `ID-02_unicode_equivalent_split` — the latter oracle-dependent and flagged for reviewer attention), **2 inconclusive** (`DIM-02_unknown_evidence_id`, `ST-02_stale_acceptance_order_valid`). These four non-pass outcomes are never counted as passing.
- Both independent mutations were introduced and detected (0 survived, 0 excluded); CLI exit codes and empty-stderr/no-traceback requirement met; determinism holds across two cwds; V2.5 tree and state hash unchanged.
