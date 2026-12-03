# M001-TEAM-014 — Independent Regression Execution Agent Notes

**Role:** independent auditor; fresh execution of regression evidence, without relying on
V2.4's own reports or result files.

**Scope / containment**
- All harnesses were executed from a byte-identical disposable copy at
  `AUDIT/tests/disposable_v24` (personal path redacted). The preserved V2.4 workspace is
  labelled `PRESERVED_V24` throughout.
- `PYTHONDONTWRITEBYTECODE=1` was set in the launching shell and inherited by every
  subprocess (including harness-spawned children), so no `__pycache__` was written.
- No installs, no network, no writes to the preserved V2.4 tree, prior audits, or git.
- The disposable copy matched all 219 baseline-tracked V2.4 files byte-for-byte before
  execution; the preserved V2.4 tree still matched `evidence/BASELINE_START.json` after
  execution (0 differences).

Interpreter: `python` 3.13 (absolute path redacted). Only two files were written as
declared outputs: `tests/results/regression_execution.json` and this notes file; helper
scripts and raw captures live only inside `tests/disposable_v24`.

## Execution record

cwd for every harness invocation below is `AUDIT/tests/disposable_v24` (redacted), except
the second determinism run (`AUDIT` root) and the read-only preservation check.

| # | Group | Exact command | Exit | Executed | Passed | Failed | Skipped | Inconclusive | Result |
|---|-------|---------------|------|----------|--------|--------|---------|--------------|--------|
| 1 | 110 V2.4 regression tests | `python -m unittest discover -s tests/regression -p 'test_*.py' -v` | 0 | 110 | 110 | 0 | 0 | 0 | PASS |
| 2 | 24 original adversarial checks | `python -m unittest discover -s tests/adversarial -p 'test_*.py' -v` | 0 | 24 | 24 | 0 | 0 | 0 | PASS |
| 3 | Six finding-specific reproduction groups | `python -m unittest tests.regression.test_v24_residuals -v` | 0 | 27 | 27 | 0 | 0 | 0 | PASS |
| 4 | 50-case independent corpus | `python tests/independent/independent_adversarial_v21.py` | 0 | 50 | 47 | 3 | 0 | 0 | Executed (3 DEFECT verdicts, not counted as passing) |
| 5 | 14 refined cases | `python tests/independent/refined_cases_v21.py` | 0 | 14 | 0 | 0 | 0 | 14 | INCONCLUSIVE |
| 6 | Six independent mutation tests | `python tests/mutation/mutation_harness_v24.py` | 0 | 6 | 6 | 0 | 0 | 0 | PASS (baseline canary `CANARY_PASS 7/7`, exit 0) |
| 7 | CLI cases (7 invocations) | `python cli/validate.py --state <fixture>` | 1/0/1/2/2/2/2 | 7 | 7 | 0 | 0 | 0 | PASS |
| 8 | Determinism, two cwds | current-state CLI with absolute script/state paths | 1 | 1 | 1 | 0 | 0 | 0 | PASS |
| 9 | Tree + state-hash preservation | read-only SHA-256 tree comparison vs `BASELINE_START.json` | 0 | 2 | 2 | 0 | 0 | 0 | PASS |

Aggregate: **241 executed, 224 passed, 3 failed, 0 skipped, 14 inconclusive.**
Groups 1, 2, 3, 6, 7, 8, 9 passed; groups 4 and 5 are recorded with explicit non-passing
classifications as detailed below. Full stdout tails, stderr, key output lines and exact
argv are in `tests/results/regression_execution.json`.

### stdout / stderr observations
- `unittest -v` emits its result stream on **stderr** (Python default); stdout is empty for
  groups 1–3. Key lines: `Ran 110 tests ... OK`, `Ran 24 tests ... OK`,
  `Ran 27 tests ... OK`. No `FAIL:`/`ERROR:` line and no traceback in any of them.
- Group 4 stdout begins `TOTAL 50 SECURE 47 DEFECT 3`; stderr empty.
- Group 5 stdout contains 14 diagnostic lines (`ready=`, `codes=`, `evidence_integrity=`)
  plus a `wrote ...` line; stderr empty.
- Group 6 stdout ends `DETECTED M1 … M6 … exit=1`; baseline canary stdout ends
  `CANARY_PASS 7/7`; stderr empty.
- Group 7 stderr was empty for all seven CLI invocations. A dedicated full-output check
  confirmed no `Traceback` in stdout or stderr. Exit codes matched the required
  current(1), valid(0), schema(1), malformed(2), invalid UTF-8(2), duplicate keys(2),
  missing file(2).
- Group 8: stdout, stderr and exit code were byte-identical between cwd
  `AUDIT/tests/disposable_v24` and `AUDIT` (both inside the audit workspace).

### Group 3 detail (six finding groups)
| Finding group | Executed | Passed | Failed |
|---|---|---|---|
| EVID-03 | 6 | 6 | 0 |
| EVID-06 | 7 | 7 | 0 |
| ID-02 | 3 | 3 | 0 |
| ID-07 | 5 | 5 | 0 |
| D-04 | 3 | 3 | 0 |
| D-05 | 3 | 3 | 0 |

### Group 6 detail (mutations)
Introduced 6, detected 6, survived 0, excluded 0 (excluded = patch target absent).
Each mutant was created and tested under
`AUDIT/tests/disposable_v24/tests/mutation/mutants/`; the preserved V2.4 tree was never
mutated. All six patch targets were present in the validator, so none was excluded.

### Group 4 non-passing cases (not counted as passing)
The independent harness returned three `DEFECT` verdicts:
- `COMB-03` — expected `E-COMBINATION-APPROVAL-DUPLICATE`, observed codes `[]`.
- `COMB-12` — expected `E-COMBINATION-APPROVAL-MISSING`, observed codes `[]`.
- `ST-02` — expected `E-TIMESTAMP-ORDER`, observed codes `[]`.

Independent code-vocabulary check of `engine/validator.py`: the first expected code is not
defined by the engine at all; the other two are defined but were not emitted by these
constructed mutations. I recorded the harness verdicts as-is and did **not** re-adjudicate
the expectation semantics. They are not counted as passing.

### Group 5 classification
The refined harness has no pass/fail oracle — it only prints observed codes, readiness and
dimension values. All 14 cases are therefore recorded as **inconclusive / observational**
and none is counted as passing.

## Not executed
None. Every requested test group was executed. No case was skipped.

## Preservation result
- V2.4 baseline-tracked files: 219 expected / 219 present, 0 SHA-256 differences.
- `state/current_assignment_state.json` hash unchanged:
  `E6DDC93C94506BA499878D642CBD29E71E1930409F4FBC9498FAE6A3009D094F`.
- Disposable copy: all 219 baseline files byte-identical to the preserved tree.

## Caveats / method notes
- The two independent Python harnesses (groups 4 and 5) import `engine.validator` from a
  hardcoded preserved-V2.4 path (read-only); they write their result JSON into the
  disposable root because their output root is derived from their own location. Reading
  the subject validator is intentional; with bytecode writing disabled this performs no
  write to `PRESERVED_V24`.
- cwd labels in the JSON are redacted; no personal path appears in either output file.
- V2.4's own reports were consulted only for context and were not used as evidence for
  any count in this record.
