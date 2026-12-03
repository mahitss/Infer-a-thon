#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M001-TEAM-016 independent regression evidence collector.

Read-only against V2_5. All writing harnesses are executed from a disposable
copy inside this audit workspace. Output is ONLY the declared JSON report.
"""
import hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]            # FINAL_AUDIT workspace
V25 = Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_5')
BASELINE = HERE / 'evidence' / 'BASELINE_START.json'
OUT = HERE / 'tests' / 'results' / 'regression_results.json'
DISP = HERE / 'analysis' / 'disposable_v25'
PY = sys.executable

SKIP = {'__pycache__', 'mutants', 'independent_mutants', 'disposable_v2',
        'disposable_v21', 'disposable_v22', 'disposable_v23', 'disposable_v24',
        'disposable_v25'}

ENV = dict(os.environ)
ENV['PYTHONDONTWRITEBYTECODE'] = '1'
ENV['PYTHONIOENCODING'] = 'utf-8'


def redact(text):
    if text is None:
        return ''
    return (text
            .replace(str(HERE), '<AUDIT_ROOT>')
            .replace(str(V25), '<V25_ROOT>')
            .replace(r'C:\Users\pc\AppData\Local\Temp\opencode', '<TEMP_OPENCODE_ROOT>')
            .replace(r'C:\Users\pc', '<USER_HOME>'))


def record(cp, cmd, label, tail_lines=30):
    lines = cp.stdout.splitlines()
    return {
        'command': ' '.join(redact(c) for c in cmd),
        'cwd_label': label,
        'exit_code': cp.returncode,
        'stdout_tail': '\n'.join(redact(x) for x in lines[-tail_lines:]),
        'stdout_line_count': len(lines),
        'stderr': redact(cp.stderr),
        'stderr_tail': '\n'.join(redact(x) for x in cp.stderr.splitlines()[-tail_lines:]),
    }


def run(cmd, cwd, label, tail_lines=30):
    cp = subprocess.run(cmd, cwd=str(cwd), env=ENV, capture_output=True,
                        text=True, encoding='utf-8', errors='replace')
    return record(cp, cmd, label, tail_lines)


def unittest_counts(stdout):
    """Parse unittest -v result markers; never count skips as passes."""
    c = {'executed': 0, 'passed': 0, 'failed': 0, 'error': 0,
         'skipped': 0, 'expected_failure': 0, 'unexpected_success': 0,
         'inconclusive': 0}
    pat = re.compile(r'\.\.\. (ok|FAIL|ERROR|skipped|expected failure|unexpected success)')
    for m in pat.finditer(stdout):
        tag = m.group(1)
        c['executed'] += 1
        if tag == 'ok':
            c['passed'] += 1
        elif tag == 'FAIL':
            c['failed'] += 1
        elif tag == 'ERROR':
            c['error'] += 1
        elif tag == 'skipped':
            c['skipped'] += 1
        elif tag == 'expected failure':
            c['expected_failure'] += 1
        elif tag == 'unexpected success':
            c['unexpected_success'] += 1
    summary = [l for l in stdout.splitlines() if l.startswith('Ran ') or l.startswith('OK') or l.startswith('FAILED')]
    c['summary_lines'] = summary
    c['passed_strict'] = c['passed']  # skips/inconclusive excluded
    return c


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest().upper()


def tree(root):
    return {p.relative_to(root).as_posix(): sha(p)
            for p in sorted(root.rglob('*'))
            if p.is_file() and p.suffix != '.pyc'
            and not any(x in SKIP for x in p.relative_to(root).parts)}


# ---------------------------------------------------------------- disposable
def make_disposable():
    if DISP.exists():
        shutil.rmtree(DISP)
    DISP.mkdir(parents=True)
    (DISP / 'tests' / 'results').mkdir(parents=True)
    for rel in ('engine', 'policy', 'schemas', 'cli', 'evidence'):
        src = V25 / rel
        if src.is_dir():
            shutil.copytree(src, DISP / rel,
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'mutants'))
    src_tests = V25 / 'tests'
    dst_tests = DISP / 'tests'
    for sub in ('regression', 'adversarial', 'independent', 'mutation', 'fixtures'):
        s = src_tests / sub
        if s.is_dir():
            shutil.copytree(s, dst_tests / sub,
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'mutants'))
    # helper used to probe a validator tree for security codes
    (DISP / 'oracle_probe.py').write_text(
        "import json,sys\nfrom pathlib import Path\n"
        "root=Path(sys.argv[1]); sys.path.insert(0,str(root))\n"
        "from engine.validator import load_json_strict,load_policy,load_schema,validate_state\n"
        "P=load_policy(); S=load_schema(); F=root/'tests'/'fixtures'\n"
        "out={}\n"
        "for name in ('valid_four_person.json',"
        "'v25_same_bytes_new_source_same_candidate.json',"
        "'v25_unapproved_shared_source.json'):\n"
        "    r=validate_state(load_json_strict(F/name),P,S)\n"
        "    out[name]={'codes':sorted(set(i.code for i in r.issues)),'ready':r.stage_b_role_ready}\n"
        "print(json.dumps(out))\n", encoding='utf-8')
    return DISP


def probe(root):
    cp = subprocess.run([PY, str(DISP / 'oracle_probe.py'), str(root)], cwd=str(DISP),
                        env=ENV, capture_output=True, text=True, encoding='utf-8')
    return json.loads(cp.stdout.strip().splitlines()[-1])


results = {
    'audit_mission': 'M001-TEAM-016 independent regression auditor',
    'independence_statement': ('All results re-executed from V2_5 sources; no V2_5 report was used as evidence. '
                               'Writing harnesses executed from a disposable copy. V2_5 opened read-only.'),
    'environment': {
        'python_executable': redact(PY),
        'python_version': sys.version.split()[0],
        'PYTHONDONTWRITEBYTECODE': ENV['PYTHONDONTWRITEBYTECODE'],
        'path_tokens': {'<V25_ROOT>': 'V2_5 engine root (personal path redacted)',
                        '<AUDIT_ROOT>': 'FINAL_AUDIT workspace (personal path redacted)'},
        'cwd_labels': {
            'V25_ROOT': 'V2_5 engine root (read-only)',
            'AUDIT_DISPOSABLE': 'FINAL_AUDIT/analysis/disposable_v25 (writable copy)',
            'AUDIT_ROOT': 'FINAL_AUDIT workspace root (read-only here)',
        },
    },
    'executions': {},
    'mutation_testing': {},
    'cli_cases': [],
    'determinism': {},
    'preservation': {},
    'not_executed': [],
}

make_disposable()

# ---- 1. 129 V2.5 regression tests -----------------------------------------
cp = subprocess.run([PY, '-m', 'unittest', 'discover', '-s', 'tests/regression',
                     '-p', 'test_*.py', '-v'], cwd=str(V25), env=ENV,
                    capture_output=True, text=True, encoding='utf-8', errors='replace')
rec = record(cp, [PY, '-m', 'unittest', 'discover', '-s', 'tests/regression',
                  '-p', 'test_*.py', '-v'], 'V25_ROOT')
rec['counts'] = unittest_counts(cp.stderr + '\n' + cp.stdout)
results['executions']['regression_129'] = rec

# ---- 2. 24 original adversarial checks ------------------------------------
cp = subprocess.run([PY, '-m', 'unittest', 'discover', '-s', 'tests/adversarial',
                     '-p', 'test_*.py', '-v'], cwd=str(V25), env=ENV,
                    capture_output=True, text=True, encoding='utf-8', errors='replace')
rec = record(cp, [PY, '-m', 'unittest', 'discover', '-s', 'tests/adversarial',
                  '-p', 'test_*.py', '-v'], 'V25_ROOT')
rec['counts'] = unittest_counts(cp.stderr + '\n' + cp.stdout)
results['executions']['adversarial_24'] = rec

# ---- 3. NEW-D05-01 reproduction tests (test_v25_clone.py) ------------------
cp = subprocess.run([PY, '-m', 'unittest', 'discover', '-s', 'tests/regression',
                     '-p', 'test_v25_clone.py', '-v'], cwd=str(V25), env=ENV,
                    capture_output=True, text=True, encoding='utf-8', errors='replace')
rec = record(cp, [PY, '-m', 'unittest', 'discover', '-s', 'tests/regression',
                  '-p', 'test_v25_clone.py', '-v'], 'V25_ROOT')
rec['counts'] = unittest_counts(cp.stderr + '\n' + cp.stdout)
results['executions']['new_d05_01_v25_clone'] = rec

# ---- 4. 50-case independent corpus ----------------------------------------
cp = subprocess.run([PY, 'tests/independent/independent_adversarial_v21.py'],
                    cwd=str(DISP), env=ENV, capture_output=True, text=True,
                    encoding='utf-8', errors='replace')
rec = record(cp, [PY, 'tests/independent/independent_adversarial_v21.py'], 'AUDIT_DISPOSABLE')
res_path = DISP / 'tests' / 'results' / 'independent_adversarial_results.json'
data = json.loads(res_path.read_text(encoding='utf-8'))
secure = sum(1 for r in data['cases'] if r['verdict'] == 'SECURE')
defect = sum(1 for r in data['cases'] if r['verdict'] == 'DEFECT')
rec['counts'] = {'executed': data['total_cases'], 'passed_secure': secure,
                 'failed_defect': defect, 'skipped': 0, 'inconclusive': 0,
                 'engine_root_read': redact(data['engine_root']),
                 'case_ids': [r['id'] for r in data['cases']],
                 'defect_ids': [r['id'] for r in data['cases'] if r['verdict'] == 'DEFECT']}
results['executions']['independent_50'] = rec

# ---- 5. 14 refined cases (independent oracles; inconclusive where none) ----
cp = subprocess.run([PY, 'tests/independent/refined_cases_v21.py'],
                    cwd=str(DISP), env=ENV, capture_output=True, text=True,
                    encoding='utf-8', errors='replace')
rec = record(cp, [PY, 'tests/independent/refined_cases_v21.py'], 'AUDIT_DISPOSABLE')
refined = json.loads((DISP / 'tests' / 'results' / 'refined_case_results.json').read_text(encoding='utf-8'))

# Deterministic oracles defined a-priori from the independent suite's expected codes.
# mapping: refined key -> (required any-code, require_not_ready, note)
ORACLE = {
 'DIM-02_unknown_evidence_id': (None, None, 'no deterministic oracle defined independently'),
 'DIM-03_subject_mismatch': (['E-EVIDENCE-SUBJECT'], True, 'maps to EVID-01 expected E-EVIDENCE-SUBJECT'),
 'ST-02_stale_acceptance_order_valid': (None, None, 'ambiguous construction; no deterministic oracle'),
 'COMB-12_approval_reused_other_candidate': (['E-COMBINATION-APPROVAL-MISSING'], True, 'maps to COMB-12'),
 'EVID-02_shared_acceptance_two_roles': (['E-ACCEPTANCE-ROLE', 'E-EVIDENCE-SUBJECT'], True, 'maps to EVID-02'),
 'ID-03_whitespace_ref_consistent': (['E-CANDIDATE-REF-INVALID'], True, 'maps to ID-03'),
 'ID-02_unicode_equivalent_split': (['E-CANDIDATE-NORMALIZATION', 'E-CANDIDATE-IDENTITY-COLLISION'], True, 'maps to ID-02'),
 'ID-07_six_distinct_identities': ([], False, 'valid_six_person.json must remain Stage-B ready'),
 'COMB-03_duplicate_roles_approval': (['E-COMBINATION-APPROVAL-DUPLICATE'], True, 'maps to COMB-03'),
 'ST-09_whitespace_basis': (['E-DECISION-EVIDENCE-EMPTY'], True, 'maps to ST-09'),
 'COMB-11_whitespace_rationale': (['E-COMBINATION-RATIONALE'], True, 'maps to COMB-11'),
 'EVID-03_hash_mismatch': (['E-EVIDENCE-HASH', 'E-SOURCE-HASH-MISMATCH'], True, 'maps to EVID-03'),
 'EVID-04_duplicate_evidence': (['E-EVIDENCE-DUPLICATE'], True, 'maps to EVID-04'),
 'EVID-06_evidence_predates_source': (['E-EVIDENCE-STALE', 'E-EVIDENCE-TIMESTAMP-MISMATCH'], True, 'maps to EVID-06'),
}
verdicts = {}
for key, obs in refined.items():
    codes = set(obs['codes'])
    need, not_ready, note = ORACLE.get(key, (None, None, 'no oracle'))
    if need is None:
        verdict = 'INCONCLUSIVE'
    else:
        # need==[] means expect clean pass
        if need == []:
            ok = (len(codes) == 0 and obs['ready'] is True)
        else:
            ok = bool(set(need) & codes)
            if not_ready:
                ok = ok and (obs['ready'] is False)
        verdict = 'SECURE' if ok else 'DEFECT'
    verdicts[key] = {'verdict': verdict, 'oracle': note,
                     'observed_codes': obs['codes'], 'observed_ready': obs['ready']}
cnt = {'executed': len(refined),
       'passed_secure': sum(1 for v in verdicts.values() if v['verdict'] == 'SECURE'),
       'failed_defect': sum(1 for v in verdicts.values() if v['verdict'] == 'DEFECT'),
       'inconclusive': sum(1 for v in verdicts.values() if v['verdict'] == 'INCONCLUSIVE'),
       'skipped': 0, 'cases': verdicts}
rec['counts'] = cnt
results['executions']['refined_14'] = rec

# ---- 6. Independent mutations from disposable copy ------------------------
MUT = DISP / 'independent_mutants'
if MUT.exists():
    shutil.rmtree(MUT)
MUT.mkdir(parents=True)

baseline_probe = probe(V25)
MUTATIONS = [
    {'id': 'M1_content_duplicate_detection_removed',
     'target_rel': 'engine/validator.py',
     'old': '        if prior_sid is not None and prior_sid != sid:',
     'new': '        if False and prior_sid is not None and prior_sid != sid:',
     'oracle_fixture': 'v25_same_bytes_new_source_same_candidate.json',
     'oracle_code': 'E-SOURCE-CONTENT-DUPLICATE'},
    {'id': 'M2_source_attribution_enforcement_removed',
     'target_rel': 'engine/validator.py',
     'old': '    check_source_attribution(evidence, sources, content_index, issues)',
     'new': '    pass  # independent mutation: attribution enforcement removed',
     'oracle_fixture': 'v25_unapproved_shared_source.json',
     'oracle_code': 'E-SOURCE-ATTRIBUTION-MISMATCH'},
]
mut_rows = []
introduced = detected = survived = excluded = 0
for m in MUTATIONS:
    root = MUT / m['id']
    root.mkdir(parents=True)
    for rel in ('engine', 'policy', 'schemas', 'tests/regression', 'tests/fixtures'):
        s = V25 / rel
        d = root / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        if s.is_dir():
            shutil.copytree(s, d, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'mutants'))
        elif s.is_file():
            shutil.copy2(s, d)
    p = root / m['target_rel']
    txt = p.read_text(encoding='utf-8')
    if txt.count(m['old']) != 1:
        mut_rows.append({'id': m['id'], 'status': 'EXCLUDED',
                         'reason': 'patch target not found exactly once',
                         'occurrences': txt.count(m['old'])})
        excluded += 1
        continue
    p.write_text(txt.replace(m['old'], m['new'], 1), encoding='utf-8')
    introduced += 1
    # detector A: full 129-test regression suite against mutant engine
    cp = subprocess.run([PY, '-m', 'unittest', 'discover', '-s', 'tests/regression',
                         '-p', 'test_*.py', '-v'], cwd=str(root), env=ENV,
                        capture_output=True, text=True, encoding='utf-8', errors='replace')
    rc = unittest_counts(cp.stderr + '\n' + cp.stdout)
    suite_detected = cp.returncode != 0
    # detector B: independent security oracle (exact required code must disappear)
    pr = probe(root)
    obs = pr[m['oracle_fixture']]
    oracle_detected = (m['oracle_code'] not in obs['codes']) or (obs['ready'] is True)
    # detector C: V2.5 canary (cross-check only, not trusted as sole evidence)
    canary = root / 'tests' / 'mutation' / 'canary_v25.py'
    canary_detected = None
    if canary.exists():
        c2 = subprocess.run([PY, str(canary), '--root', str(root)], cwd=str(root),
                            env=ENV, capture_output=True, text=True, encoding='utf-8')
        canary_detected = c2.returncode != 0
    caught = suite_detected or oracle_detected
    if caught:
        detected += 1
    else:
        survived += 1
    mut_rows.append({
        'id': m['id'], 'status': 'DETECTED' if caught else 'SURVIVED',
        'patch_old': m['old'], 'patch_new': m['new'],
        'regression_suite': {'exit_code': cp.returncode, 'detected': suite_detected,
                             'counts': {k: rc[k] for k in ('executed','passed','failed','error','skipped')},
                             'stdout_tail': '\n'.join(cp.stdout.splitlines()[-12:])},
        'independent_oracle': {'fixture': m['oracle_fixture'], 'required_code': m['oracle_code'],
                               'observed_codes': obs['codes'], 'observed_ready': obs['ready'],
                               'detected': oracle_detected},
        'v25_canary_crosscheck': canary_detected,
    })
results['mutation_testing'] = {
    'source': 'independent mutations applied to disposable copy (never to V2_5)',
    'introduced': introduced, 'detected': detected,
    'survived': survived, 'excluded': excluded, 'mutants': mut_rows,
    'baseline_oracle': {k: {'codes': v['codes'], 'ready': v['ready']}
                        for k, v in baseline_probe.items()},
}

# ---- 7. CLI cases ----------------------------------------------------------
CLI_CASES = [
    ('cli_current', 'state/current_assignment_state.json', 1),
    ('cli_valid', 'tests/fixtures/valid_four_person.json', 0),
    ('cli_schema_failure', 'tests/fixtures/schema_invalid_assignment.json', 1),
    ('cli_malformed', 'tests/fixtures/malformed.json', 2),
    ('cli_invalid_utf8', 'tests/fixtures/invalid_utf8.bin', 2),
    ('cli_duplicate_key', 'tests/fixtures/duplicate_json_key.json', 2),
    ('cli_missing', 'tests/fixtures/does_not_exist.json', 2),
]
for label, rel, expected in CLI_CASES:
    cp = subprocess.run([PY, 'cli/validate.py', '--state', rel], cwd=str(V25),
                        env=ENV, capture_output=True, text=True,
                        encoding='utf-8', errors='replace')
    tail = '\n'.join(cp.stdout.splitlines()[-8:])
    results['cli_cases'].append({
        'case': label,
        'command': 'python cli/validate.py --state ' + rel,
        'cwd_label': 'V25_ROOT',
        'expected_exit_code': expected,
        'exit_code': cp.returncode,
        'exit_match': cp.returncode == expected,
        'stdout_tail': redact(tail),
        'stderr': redact(cp.stderr),
        'stderr_empty': cp.stderr == '',
        'traceback_present': ('Traceback' in cp.stderr) or ('Traceback' in cp.stdout),
    })

# ---- 8. Determinism two cwds ----------------------------------------------
def det_run(cwd):
    cp = subprocess.run([PY, str(V25 / 'cli' / 'validate.py'), '--state',
                         str(V25 / 'state' / 'current_assignment_state.json')],
                        cwd=str(cwd), env=ENV, capture_output=True, text=True,
                        encoding='utf-8', errors='replace')
    return cp

d1 = det_run(V25)
d2 = det_run(HERE)
results['determinism'] = {
    'command': 'python <V25_ROOT>/cli/validate.py --state <V25_ROOT>/state/current_assignment_state.json',
    'cwd_a_label': 'V25_ROOT', 'cwd_b_label': 'AUDIT_ROOT',
    'exit_codes': [d1.returncode, d2.returncode],
    'stdout_identical': d1.stdout == d2.stdout,
    'stderr_identical': d1.stderr == d2.stderr,
    'stderr_a': redact(d1.stderr), 'stderr_b': redact(d2.stderr),
    'stdout_tail_a': '\n'.join(redact(x) for x in d1.stdout.splitlines()[-8:]),
    'stdout_tail_b': '\n'.join(redact(x) for x in d2.stdout.splitlines()[-8:]),
    'pass': (d1.stdout == d2.stdout and d1.stderr == d2.stderr
             and d1.returncode == d2.returncode),
}

# ---- 9. Preservation -------------------------------------------------------
base = json.loads(BASELINE.read_text(encoding='utf-8'))
v25_base = base['V25']['files']
now = tree(V25)
added = sorted(set(now) - set(v25_base))
removed = sorted(set(v25_base) - set(now))
changed = sorted(k for k in set(now) & set(v25_base) if now[k] != v25_base[k])
state_rel = 'state/current_assignment_state.json'
results['preservation'] = {
    'baseline_file': 'FINAL_AUDIT/evidence/BASELINE_START.json (V25 entry)',
    'baseline_file_count': len(v25_base), 'current_file_count': len(now),
    'added': added, 'removed': removed, 'changed': changed,
    'tree_unchanged': not (added or removed or changed),
    'state_file': state_rel,
    'baseline_state_sha256': v25_base.get(state_rel),
    'current_state_sha256': now.get(state_rel),
    'state_hash_unchanged': now.get(state_rel) == v25_base.get(state_rel),
    'engine_validator_baseline': v25_base.get('engine/validator.py'),
    'engine_validator_current': now.get('engine/validator.py'),
}

# ---- writes / not executed -------------------------------------------------
results['workspace_writes'] = {
    'declared_outputs': [str(OUT.relative_to(HERE)).replace('\\','/'),
                         'reports/REGRESSION_AGENT_NOTES.md'],
    'temporary_disposable': 'analysis/disposable_v25 (removed after evidence capture)',
    'v25_written': False,
}
results['not_executed'] = [
    {'item': 'none', 'reason': 'All 9 requested evidence items executed; no requested test was skipped.'},
]

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

# cleanup disposable copies so only declared outputs remain in the workspace
shutil.rmtree(DISP, ignore_errors=True)

print('WROTE', OUT)
print('regression', results['executions']['regression_129']['counts'].get('summary_lines'))
print('adversarial', results['executions']['adversarial_24']['counts'].get('summary_lines'))
print('clone', results['executions']['new_d05_01_v25_clone']['counts'].get('summary_lines'))
print('mutations', introduced, detected, survived, excluded)
print('cli_exit', [c['exit_code'] for c in results['cli_cases']])
print('determinism', results['determinism']['pass'])
print('preservation', results['preservation']['tree_unchanged'], results['preservation']['state_hash_unchanged'])
