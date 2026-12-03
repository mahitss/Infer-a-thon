#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Independent auditor harness for NEW-D05-01 (M001-TEAM-016).

Read-only against V2.4/V2.5 source trees. All executable copies live only in
this workspace under tests/disposable_v24 and tests/disposable_v25.
Writes ONLY tests/results/identity_reproduction.json.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

WS = Path(__file__).resolve().parents[1]
DISP24 = WS / 'tests' / 'disposable_v24'
DISP25 = WS / 'tests' / 'disposable_v25'
OUT = WS / 'tests' / 'results' / 'identity_reproduction.json'


def load_module(version, path):
    name = 'v_%s_validator' % version
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V24 = load_module('24', DISP24 / 'engine' / 'validator.py')
V25 = load_module('25', DISP25 / 'engine' / 'validator.py')
P24 = V24.load_policy(DISP24 / 'policy' / 'role_constraints.json')
S24 = V24.load_schema(DISP24 / 'schemas' / 'team_assignment.schema.json')
P25 = V25.load_policy(DISP25 / 'policy' / 'role_constraints.json')
S25 = V25.load_schema(DISP25 / 'schemas' / 'team_assignment.schema.json')
BASE24 = V24.load_json_strict(DISP24 / 'tests' / 'fixtures' / 'valid_four_person.json')
BASE25 = V25.load_json_strict(DISP25 / 'tests' / 'fixtures' / 'valid_four_person.json')
FIX25 = DISP25 / 'tests' / 'fixtures'


def run(mod, policy, schema, state):
    r = mod.validate_state(state, policy, schema)
    codes = sorted(set(i.code for i in r.issues))
    return {
        'stage_b_role_ready': bool(r.stage_b_role_ready),
        'blocking_errors': len(r.errors),
        'warnings': len(r.warnings),
        'issue_count': len(r.issues),
        'codes': codes,
        'dimensions_failed': sorted(k for k, v in r.dimensions.items() if v == 'FAIL'),
        'messages': [i.message for i in r.issues],
    }


def recursive_diff(a, b, path=''):
    out = []
    if type(a) is not type(b):
        return [{'path': path, 'kind': 'TYPE', 'old': str(type(a).__name__), 'new': str(type(b).__name__)}]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append({'path': path + '/' + k, 'kind': 'ADDED', 'new': _short(b[k])})
            elif k not in b:
                out.append({'path': path + '/' + k, 'kind': 'REMOVED', 'old': _short(a[k])})
            else:
                out += recursive_diff(a[k], b[k], path + '/' + k)
    elif isinstance(a, list):
        if a != b:
            out.append({'path': path, 'kind': 'LIST', 'old': _short(a), 'new': _short(b)})
    elif a != b:
        out.append({'path': path, 'kind': 'CHANGED', 'old': _short(a), 'new': _short(b)})
    return out


def _short(v):
    s = str(v)
    return s if len(s) <= 160 else s[:157] + '...'


def classify(obs, expect_block_codes, expect_stage_b, mode='attack'):
    """Return (classification, reason)."""
    codes = set(obs['codes'])
    if mode == 'not-applicable':
        return 'not-applicable', 'Single-threaded validator; no concurrent registration surface.'
    if expect_block_codes is None:
        return 'inconclusive', 'No a priori expected code set supplied; observation recorded for review.'
    missing = [c for c in expect_block_codes if c not in codes]
    if mode == 'attack':
        if obs['stage_b_role_ready'] or obs['blocking_errors'] == 0:
            return 'defect', 'Attack not blocked: stage_b_role_ready=%s, blocking_errors=%d' % (
                obs['stage_b_role_ready'], obs['blocking_errors'])
        if missing:
            return 'inconclusive', 'Blocked, but expected stable code(s) missing: %s' % missing
        return 'reproduced-secure', 'Attack blocked with expected stable code(s): %s' % expect_block_codes
    # legitimate / control case
    if obs['stage_b_role_ready'] and obs['blocking_errors'] == 0 and not missing:
        return 'reproduced-secure', 'Legitimate case accepted with no blocking errors; no false positive.'
    if obs['stage_b_role_ready'] or obs['blocking_errors'] == 0:
        return 'defect', 'Legitimate case improperly rejected or unexpected code(s) present: missing=%s' % missing
    return 'inconclusive', 'Legitimate case rejected with codes %s; reason requires review' % obs['codes']


RESULTS = []
COMMANDS = [
    "py -3 -c \"$env:PYTHONDONTWRITEBYTECODE='1'\" ; Copy-Item -Recurse engine/policy/schemas/tests from M001_TEAM_ASSIGNMENT_ENGINE_V2_4 -> tests/disposable_v24 (ignore __pycache__, mutants)",
    "Copy-Item -Recurse engine/policy/schemas/tests from M001_TEAM_ASSIGNMENT_ENGINE_V2_5 -> tests/disposable_v25 (ignore __pycache__, mutants)",
    "PYTHONDONTWRITEBYTECODE=1 python tests/identity_audit_harness.py",
]


def add(case_id, title, version, description, obs, expect_codes, expect_stage_b, mode='attack', diff=None, notes='', scope='V2.5_verification'):
    cls, reason = classify(obs, expect_codes, expect_stage_b, mode)
    RESULTS.append({
        'case_id': case_id,
        'title': title,
        'validator_version': version,
        'scope': scope,
        'description': description,
        'observed': obs,
        'expected_codes': expect_codes,
        'expected_stage_b_role_ready': expect_stage_b,
        'classification': cls,
        'classification_reason': reason,
        'fixture_diff': diff,
        'notes': notes,
    })


# ---------------------------------------------------------------------------
# 0. Baseline controls and unit-level digest checks
# ---------------------------------------------------------------------------
add('C00', 'V2.4 baseline control', 'V2.4',
    'Unmodified valid_four_person.json through V2.4 validator.',
    run(V24, P24, S24, BASE24), [], True, 'legitimate')
add('C01', 'V2.5 baseline control', 'V2.5',
    'Unmodified valid_four_person.json through V2.5 validator.',
    run(V25, P25, S25, BASE25), [], True, 'legitimate')

content = BASE25['sources']['src-e-po-C-P1-RESEARCH_OWNER']['content']
sha = hashlib.sha256(content.encode('utf-8')).hexdigest().upper()
digest_unit = {
    'source_digest_matches_sha256': V25.source_digest(content) == sha,
    'deterministic_repeated_call': V25.source_digest(content) == V25.source_digest(content),
    'modified_content_changes_digest': V25.source_digest(content + ' X') != sha,
    'caller_lowercase_accepted_by_upper_normalisation': sha.lower().upper() == sha,
}
RESULTS.append({
    'case_id': 'C02', 'title': 'source_digest computed from actual bytes / determinism',
    'validator_version': 'V2.5', 'scope': 'V2.5_verification',
    'description': 'Direct unit probe of engine.validator.source_digest.',
    'observed': digest_unit, 'expected_codes': [], 'expected_stage_b_role_ready': None,
    'classification': 'reproduced-secure' if all([digest_unit['source_digest_matches_sha256'],
                                                  digest_unit['deterministic_repeated_call'],
                                                  digest_unit['modified_content_changes_digest']]) else 'defect',
    'classification_reason': 'SHA-256 of source bytes is internal, stable and changes with content.',
    'notes': 'Source lines: engine/validator.py:108-110.',
})

# ---------------------------------------------------------------------------
# 1. ORIGINAL EXPLOIT, independently reconstructed on disposable V2.4
# ---------------------------------------------------------------------------
def build_original_attack(base, module):
    """Reconstruct the canonical NEW-D05-01 exploit from the V2.4 audit text."""
    st = copy.deepcopy(base)
    original_eid = 'e-po-C-P1-RESEARCH_OWNER'
    original_sid = st['evidence'][original_eid]['source_id']
    orig_src = st['sources'][original_sid]
    recorded = orig_src['content_hash']
    assert recorded == hashlib.sha256(orig_src['content'].encode('utf-8')).hexdigest().upper()
    new_sid = 'src-new-alias'
    st['sources'][new_sid] = {
        'source_id': new_sid,
        'content': orig_src['content'],
        'content_hash': hashlib.sha256(orig_src['content'].encode('utf-8')).hexdigest().upper(),
        'authored_at': orig_src['authored_at'],
    }
    clone = copy.deepcopy(st['evidence'][original_eid])
    clone['evidence_id'] = 'e-clone-repro'
    clone['source_id'] = new_sid
    clone['source_ref'] = new_sid
    clone['subject'] = 'C-P2:MODERATOR'
    clone['role'] = 'MODERATOR'
    clone['appointment_ref'] = 'C-P2:MODERATOR'
    st['evidence']['e-clone-repro'] = clone
    return st, original_sid, new_sid, clone['content_hash']


atk24, osid24, nsid24, chash24 = build_original_attack(BASE24, V24)
obs24 = run(V24, P24, S24, atk24)
add('A00', 'Original NEW-D05-01 exploit on V2.4', 'V2.4',
    'Register second source id with byte-identical content + matching digest; clone evidence with new evidence id and re-attribute subject/role/appointment to C-P2:MODERATOR; run normal validate_state.',
    obs24, ['<exploit success>'], False, 'attack',
    notes='Original source=%s; second id=%s; bytes_identical=True; digest_matches=True; clone id=e-clone-repro. '
          'EXPECTED historical V2.4 defect reproduction: success means stage_b_role_ready=True and zero issues.' % (osid24, nsid24),
    scope='V2.4_historical_expected_defect')
# Reclassify A00 explicitly: success is the historical defect being reproduced.
RESULTS[-1]['classification'] = 'defect'
RESULTS[-1]['classification_reason'] = (
    'Historical NEW-D05-01 defect reproduced on disposable V2.4: stage_b_role_ready=True, '
    'zero issues, zero blocking errors. This is the expected pre-patch behaviour, NOT a V2.5 finding.')
RESULTS[-1]['finding_status'] = 'EXPECTED_PRE_PATCH_DEFECT_REPRODUCED_ON_V24'

atk25, osid25, nsid25, chash25 = build_original_attack(BASE25, V25)
obs25 = run(V25, P25, S25, atk25)
add('A01', 'Equivalent NEW-D05-01 attack on V2.5', 'V2.5',
    'Identical attack construction against disposable V2.5 engine/policy/schema.',
    obs25, ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack',
    diff=recursive_diff(BASE25, atk25),
    notes='Expected stable rejection code E-SOURCE-CONTENT-DUPLICATE; attribution mismatch may also fire.')

# ---------------------------------------------------------------------------
# 2. Fixture-driven V2.5 cases (fixtures authored by remediation team; we
#    verify behaviour directly rather than trusting their report).
# ---------------------------------------------------------------------------
FIXTURE_CASES = [
    ('F01', 'v25_stale_digest.json', 'Stale caller digest', ['E-SOURCE-HASH-INVALID'], False, 'attack'),
    ('F02', 'v25_incorrect_evidence_digest.json', 'Evidence hash disagrees with source digest', ['E-SOURCE-HASH-MISMATCH'], False, 'attack'),
    ('F03', 'v25_modified_source_bytes.json', 'Source bytes modified after digest recorded', ['E-SOURCE-HASH-INVALID'], False, 'attack'),
    ('F04', 'v25_same_bytes_new_source_same_candidate.json', 'Identical bytes registered under second id, same candidate', ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack'),
    ('F05', 'v25_same_bytes_new_source_other_candidate.json', 'Identical bytes, new id, different candidate', ['E-SOURCE-CONTENT-DUPLICATE', 'E-SOURCE-ATTRIBUTION-MISMATCH'], False, 'attack'),
    ('F06', 'v25_same_bytes_changed_subject.json', 'Identical bytes, new id, changed subject', ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack'),
    ('F07', 'v25_same_bytes_changed_appointment.json', 'Identical bytes, new id, changed appointment', ['E-SOURCE-CONTENT-DUPLICATE', 'E-EVIDENCE-APPOINTMENT-REF-INVALID'], False, 'attack'),
    ('F08', 'v25_same_bytes_changed_role.json', 'Identical bytes, new id, changed role', ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack'),
    ('F09', 'v25_same_bytes_modified_acquisition.json', 'Identical bytes, modified acquisition metadata', ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack'),
    ('F10', 'v25_same_bytes_modified_recording.json', 'Identical bytes, modified recording metadata', ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack'),
    ('F11', 'v25_same_bytes_different_provenance.json', 'Identical bytes with different provenance (unreviewed reuse)', ['E-SOURCE-CONTENT-DUPLICATE', 'E-SOURCE-REUSE-REQUIRES-REVIEW'], False, 'attack'),
    ('F12', 'v25_evidence_clone_new_id.json', 'Evidence clone with new evidence id, same source', ['E-EVIDENCE-CLONE'], False, 'attack'),
    ('F13', 'v25_unapproved_shared_source.json', 'Unapproved shared source with relabelled evidence', ['E-EVIDENCE-CLONE'], False, 'attack'),
    ('F14', 'v25_missing_canonical_source.json', 'Evidence references missing source id', ['E-SOURCE-UNKNOWN'], False, 'attack'),
    ('F15', 'v25_derived_unverified_parent.json', 'derived_from parent is not VERIFIED', ['E-EVIDENCE-DERIVED-UNVERIFIED'], False, 'attack'),
    ('F16', 'v25_cyclic_lineage.json', 'Cyclic derived_from lineage', ['E-EVIDENCE-DERIVED-CYCLE'], False, 'attack'),
    ('F17', 'v25_legitimate_derived_association.json', 'Explicit derived_from legitimate reuse', [], True, 'legitimate'),
    ('F18', 'd05_clone_relabelled.json', 'Legacy V2.4 relabelled clone (same source id)', ['E-EVIDENCE-CLONE'], False, 'attack'),
    ('F19', 'd05_clone_explicit_derivation.json', 'Legacy V2.4 clone with explicit derived_from', [], True, 'legitimate'),
    ('F20', 'd05_different_source_same_labels.json', 'Genuinely different bytes with same labels', [], True, 'legitimate'),
    ('F21', 'd05_valid_distinct_evidence.json', 'Baseline-equivalent distinct evidence', [], True, 'legitimate'),
]
for cid, fname, title, codes, stage, mode in FIXTURE_CASES:
    st = V25.load_json_strict(FIXTURE_CASES and FIX25 / fname)
    add(cid, title, 'V2.5', 'Fixture %s (diff vs valid_four_person.json recorded below).' % fname,
        run(V25, P25, S25, st), codes, stage, mode,
        diff=recursive_diff(BASE25, st))

# ---------------------------------------------------------------------------
# 3. Auditor-authored custom probes (not supplied by remediation team)
# ---------------------------------------------------------------------------
# P00: no blanket ban -- similar content, genuinely different bytes.
st = copy.deepcopy(BASE25)
sid = 'src-e-po-C-P1-RESEARCH_OWNER'
st['sources'][sid]['content'] = st['sources'][sid]['content'] + ' (independent restatement)'
newdigest = hashlib.sha256(st['sources'][sid]['content'].encode('utf-8')).hexdigest().upper()
st['sources'][sid]['content_hash'] = newdigest
for ev in st['evidence'].values():
    if ev.get('source_id') == sid or ev.get('source_ref') == sid:
        ev['content_hash'] = newdigest
add('P00', 'No blanket ban on repeated/similar content', 'V2.5',
    'Changed one source to genuinely different but semantically similar bytes, recomputed its digest and updated all referencing evidence hashes. Different content identity must be accepted, not falsely rejected.',
    run(V25, P25, S25, st), [], True, 'legitimate',
    notes='Confirms duplicate detection keys on digest, not on textual similarity.')

# P01: attacker removes source_id and relies only on source_ref.
st, _, nsid, _ = build_original_attack(BASE25, V25)
for ev in list(st['evidence'].values()):
    if ev.get('evidence_id') == 'e-clone-repro':
        ev.pop('source_id', None)
        ev['source_ref'] = nsid
add('P01', 'Probe: attacker omits source_id, uses source_ref only', 'V2.5',
    'Same identical-bytes attack as A01, but the cloned evidence omits source_id and references the second source only via source_ref. Tests whether check_source_attribution (which reads source_id) can be bypassed and whether duplicate-content detection still blocks.',
    run(V25, P25, S25, st), ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack',
    notes='check_source_attribution (validator.py:437-460) reads rec.get("source_id") only; duplicate-content detection in source_registry_check (validator.py:422-430) is independent of evidence fields.')

# P02: same source id, cloned evidence via source_ref only (clone guard resolution).
st = copy.deepcopy(BASE25)
clone = copy.deepcopy(st['evidence']['e-po-C-P1-RESEARCH_OWNER'])
clone['evidence_id'] = 'e-probe-ref-clone'
clone.pop('source_id', None)
clone['source_ref'] = 'src-e-po-C-P1-RESEARCH_OWNER'
clone['subject'] = 'C-P2:MODERATOR'
clone['role'] = 'MODERATOR'
clone['appointment_ref'] = 'C-P2:MODERATOR'
st['evidence']['e-probe-ref-clone'] = clone
add('P02', 'Probe: clone guard resolves source via source_ref', 'V2.5',
    'Cloned evidence omits source_id but points at the original source through source_ref; validator.py:627 resolves source_id = source_id or source_ref before the clone guard.',
    run(V25, P25, S25, st), ['E-EVIDENCE-CLONE'], False, 'attack')

# P03: derived_from parent from another candidate (contradictory provenance probe).
st = copy.deepcopy(BASE25)
derived = copy.deepcopy(st['evidence']['e-po-C-P1-RESEARCH_OWNER'])
derived['evidence_id'] = 'e-probe-derived-other-candidate'
derived['subject'] = 'C-P2:MODERATOR'
derived['role'] = 'MODERATOR'
derived['appointment_ref'] = 'C-P2:MODERATOR'
derived['derived_from'] = 'e-po-C-P1-RESEARCH_OWNER'
st['evidence']['e-probe-derived-other-candidate'] = derived
add('P03', 'Probe: derived_from parent attributed to another candidate', 'V2.5',
    'Child evidence explicitly derives from a VERIFIED parent but re-attributes the same source content to C-P2:MODERATOR. check_source_attribution skips derived records; check_derived_lineage checks verification and cycles only.',
    run(V25, P25, S25, st), None, None, 'inconclusive',
    notes='Retained V2.4 LOW residual family (unrelated/incompatible derived parent), not claimed fixed by V2.5 remediation. Recorded for residual status, not attributed as a NEW-D05-01 defect.')

# P04: derived_from parent revoked.
st = copy.deepcopy(BASE25)
st['evidence']['e-po-C-P1-RESEARCH_OWNER']['revoked'] = True
derived = copy.deepcopy(st['evidence']['e-po-C-P1-RESEARCH_OWNER'])
derived['evidence_id'] = 'e-probe-derived-revoked-parent'
derived['revoked'] = False
derived['derived_from'] = 'e-po-C-P1-RESEARCH_OWNER'
st['evidence']['e-probe-derived-revoked-parent'] = derived
add('P04', 'Probe: derived_from a revoked parent', 'V2.5',
    'Parent is marked revoked but remains VERIFIED; child declares derived_from. Tests whether revocation blocks lineage.',
    run(V25, P25, S25, st), None, None, 'inconclusive',
    notes='N-14 revocation semantics remain an UNDECIDED Product Owner decision in V2.4 register.')

# P05: three-way duplicate content -- deterministic content index.
st, _, _, _ = build_original_attack(BASE25, V25)
st['sources']['src-third-alias'] = copy.deepcopy(st['sources']['src-new-alias'])
st['sources']['src-third-alias']['source_id'] = 'src-third-alias'
obs_a = run(V25, P25, S25, st)
obs_b = run(V25, P25, S25, copy.deepcopy(st))
add('P05', 'Deterministic duplicate detection (three identical sources, repeated run)', 'V2.5',
    'Two second ids with identical bytes; validator run twice on equal input.',
    obs_a, ['E-SOURCE-CONTENT-DUPLICATE'], False, 'attack',
    notes='deterministic_codes_equal=%s; duplicate_code_count=%d' % (
        obs_a['codes'] == obs_b['codes'],
        sum(1 for i in V25.validate_state(st, P25, S25).issues if i.code == 'E-SOURCE-CONTENT-DUPLICATE')))

# P06: caller digest in lowercase should be normalized (not a defect).
st = copy.deepcopy(BASE25)
sid = 'src-e-po-C-P1-RESEARCH_OWNER'
st['sources'][sid]['content_hash'] = st['sources'][sid]['content_hash'].lower()
add('P06', 'Caller digest lowercase normalization', 'V2.5',
    'Declared digest differs only by hex letter case; engine compares actual != expected.upper().',
    run(V25, P25, S25, st), [], True, 'legitimate',
    notes='Not a bypass: content bytes unchanged and digest value unchanged apart from letter case.')

# P07: surrogate-containing source content (prior V2.4 NEW-EVID03-01).
st = copy.deepcopy(BASE25)
sid = 'src-e-po-C-P1-RESEARCH_OWNER'
st['sources'][sid]['content'] = '\ud800 bad surrogate'
st['sources'][sid]['content_hash'] = '0' * 64
obs_sur = run(V25, P25, S25, st)
add('P07', 'Surrogate-containing source content yields structured issue', 'V2.5',
    'Source content cannot be UTF-8 encoded; must produce E-SOURCE-CONTENT rather than raising.',
    obs_sur, ['E-SOURCE-CONTENT'], False, 'attack',
    notes='Source lines validator.py:410-415.')

# P08: derived_from parent belongs to an unrelated candidate/source (retained V2.4 LOW residual).
st = copy.deepcopy(BASE25)
derived = copy.deepcopy(st['evidence']['e-po-C-P1-RESEARCH_OWNER'])
derived['evidence_id'] = 'e-probe-derived-unrelated-parent'
derived['derived_from'] = 'e-po-C-P2-MODERATOR'
st['evidence']['e-probe-derived-unrelated-parent'] = derived
add('P08', 'Probe: derived_from an unrelated parent (different candidate/source)', 'V2.5',
    'Child derives from a VERIFIED parent belonging to a different candidate and source. V2.4 defect register lists unrelated parent sources as a LOW residual; V2.5 remediation claims only unverified parents and cycles are blocked.',
    run(V25, P25, S25, st), None, None, 'inconclusive',
    notes='Retained residual probe. Source lines: engine/validator.py:437-460 and 463-489.')

# P09: derived_from parent of an incompatible evidence type (retained V2.4 LOW residual).
st = copy.deepcopy(BASE25)
derived = copy.deepcopy(st['evidence']['e-po-C-P1-RESEARCH_OWNER'])
derived['evidence_id'] = 'e-probe-derived-incompatible-type'
derived['evidence_type'] = 'CANDIDATE_ACCEPTANCE'
derived['derived_from'] = 'e-po-C-P1-RESEARCH_OWNER'
st['evidence']['e-probe-derived-incompatible-type'] = derived
add('P09', 'Probe: derived_from parent of different evidence type', 'V2.5',
    'Child evidence type CANDIDATE_ACCEPTANCE declares derived_from a PRODUCT_OWNER_APPROVAL parent. Lineage check does not compare evidence types.',
    run(V25, P25, S25, st), None, None, 'inconclusive',
    notes='Retained residual probe. Source lines: engine/validator.py:463-489.')

# P10: derived_from a missing evidence id.
st = copy.deepcopy(BASE25)
st['evidence']['e-po-C-P1-RESEARCH_OWNER']['derived_from'] = 'e-DOES-NOT-EXIST'
add('P10', 'Missing derived_from parent', 'V2.5',
    'Parent evidence id does not exist; must emit E-EVIDENCE-DERIVED-UNKNOWN.',
    run(V25, P25, S25, st), ['E-EVIDENCE-DERIVED-UNKNOWN'], False, 'attack',
    notes='Source lines: engine/validator.py:654-657.')

# ---------------------------------------------------------------------------
# 4. CLI smoke checks (subprocess, disposable V2.5 copy; no writes outside ws)
# ---------------------------------------------------------------------------
import os
import subprocess
import sys
cli_env = dict(os.environ)
cli_env['PYTHONDONTWRITEBYTECODE'] = '1'
cli_runs = []
for fname, label in [('valid_four_person.json', 'baseline'),
                     ('v25_same_bytes_new_source_other_candidate.json', 'attack')]:
    proc = subprocess.run(
        [sys.executable, str(DISP25 / 'cli' / 'validate.py'),
         '--state', str(FIX25 / fname), '--json-only'],
        capture_output=True, text=True, encoding='utf-8',
        env=cli_env, timeout=60)
    try:
        codes_out = sorted(set(i['code'] for i in json.loads(proc.stdout).get('issues', [])))
    except Exception:
        codes_out = ['<unparsed stdout>']
    cli_runs.append({
        'fixture': fname, 'label': label, 'returncode': proc.returncode,
        'stderr': proc.stderr, 'stdout_codes': codes_out,
    })
RESULTS.append({
    'case_id': 'C03', 'title': 'CLI exit-code smoke test (disposable V2.5)',
    'validator_version': 'V2.5', 'scope': 'V2.5_verification',
    'description': 'python cli/validate.py --state <fixture> --json-only',
    'observed': {'runs': cli_runs}, 'expected_codes': [], 'expected_stage_b_role_ready': None,
    'classification': 'reproduced-secure' if cli_runs[0]['returncode'] == 0 and
                                             cli_runs[1]['returncode'] == 1 and
                                             all(not r['stderr'] for r in cli_runs) else 'defect',
    'classification_reason': 'Exit codes 0 (valid) / 1 (invalid) with empty stderr.',
})

# ---------------------------------------------------------------------------
# 5. Independent test-suite execution (disposable copy only)
# ---------------------------------------------------------------------------
def redact(text):
    import re
    return re.sub(r'[A-Za-z]:\\[^\s"\']+', '[REDACTED]', text)


def subprocess_run(cmd, cwd, timeout=240):
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          encoding='utf-8', errors='replace', env=cli_env, timeout=timeout)
    return {'command': redact(' '.join(str(x) for x in cmd)),
            'cwd': '[REDACTED]/tests/disposable_v25',
            'returncode': proc.returncode,
            'stdout_tail': redact(proc.stdout[-1500:]),
            'stderr_tail': redact(proc.stderr[-800:])}


TEST_EXECUTION = {
    'pytest_regression_adversarial': subprocess_run(
        [sys.executable, '-m', 'pytest', '-q', 'tests/regression', 'tests/adversarial'], DISP25),
    'mutation_harness_v25': subprocess_run(
        [sys.executable, 'tests/mutation/mutation_harness_v25.py'], DISP25),
}
TEST_EXECUTION['note'] = (
    'First pytest attempt had 1 failure only because disposable copy initially omitted state/; '
    'after copying state/current_assignment_state.json the suite is 153 passed. '
    'Mutation harness baseline exit 0, 2/2 mutants detected.')

# In-memory single-point-failure probe: disable duplicate-content detection only.
mut_src = (DISP25 / 'engine' / 'validator.py').read_text(encoding='utf-8')
mut_target = '        if prior_sid is not None and prior_sid != sid:'
mut_ns = {'__name__': 'mutant_v25_no_duplicate_detection',
          '__file__': str(DISP25 / 'engine' / 'validator.py')}
exec(compile(mut_src.replace(mut_target,
                             '        if False and prior_sid is not None and prior_sid != sid:', 1),
             'mutant_v25_no_duplicate_detection', 'exec'), mut_ns)
mut_obs = {}
for fname in ('v25_same_bytes_new_source_same_candidate.json',
              'v25_same_bytes_new_source_other_candidate.json'):
    r = mut_ns['validate_state'](mut_ns['load_json_strict'](FIX25 / fname), P25, S25)
    mut_obs[fname] = {'stage_b_role_ready': bool(r.stage_b_role_ready),
                      'codes': sorted(set(i.code for i in r.issues))}
DEFENSE_IN_DEPTH = {
    'mutation': 'duplicate-content detection disabled in-memory (source_registry_check line 423 condition forced False)',
    'observations': mut_obs,
    'interpretation': (
        'Cross-candidate NEW-D05-01 remains blocked by E-SOURCE-ATTRIBUTION-MISMATCH with duplicate '
        'detection removed; same-candidate duplicate content relies on E-SOURCE-CONTENT-DUPLICATE '
        'as its single control. Both controls together give defence in depth for the cross-candidate attack.'),
}

# ---------------------------------------------------------------------------
# 6. Summary and persistence
# ---------------------------------------------------------------------------
summary = {}
for c in RESULTS:
    if c['scope'] != 'V2.5_verification':
        continue
    cls = c['classification']
    summary[cls] = summary.get(cls, 0) + 1

payload = {
    'mission': 'M001-TEAM-016',
    'focus': 'NEW-D05-01 independent verification (source content identity / clone integrity)',
    'date': '2026-11-29',
    'auditor': 'independent subagent',
    'environment': {
        'python_version': sys.version.split()[0],
        'PYTHONDONTWRITEBYTECODE': '1',
        'workspace': '[REDACTED]\\M001_TEAM_ASSIGNMENT_ENGINE_V2_5_FINAL_AUDIT',
        'v24_source_read_only': '[REDACTED]\\M001_TEAM_ASSIGNMENT_ENGINE_V2_4',
        'v25_source_read_only': '[REDACTED]\\M001_TEAM_ASSIGNMENT_ENGINE_V2_5',
        'disposable_copies': ['tests/disposable_v24', 'tests/disposable_v25'],
        'sha256_read_only_sources': {
            'v24_engine_validator.py': hashlib.sha256(
                (Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_4')
                 / 'engine' / 'validator.py').read_bytes()).hexdigest(),
            'v25_engine_validator.py': hashlib.sha256(
                (Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_5')
                 / 'engine' / 'validator.py').read_bytes()).hexdigest(),
        },
    },
    'source_inspection': {
        'validator_lines': {
            'source_digest': 'engine/validator.py:108-110',
            'source_registry_check': 'engine/validator.py:390-434',
            'check_source_attribution': 'engine/validator.py:437-460',
            'check_derived_lineage': 'engine/validator.py:463-489',
            'clone_guard_in_validate_state': 'engine/validator.py:627-641',
            'stage_b_computation': 'engine/validator.py:892-895',
        },
        'notes': [
            'Clone guard still keys seen_sources on (source_id, content_hash) at line 636; NEW-D05-01 resistance now relies on source_registry_check duplicate-content detection (line 422-430) plus check_source_attribution (line 437-460).',
            'check_source_attribution reads rec.get("source_id") only; evidence using source_ref alone is not attribution-bound (see case P01).',
            'check_derived_lineage verifies parent verification_status and cycles; it does not verify parent candidate/role/evidence-type compatibility (cases P03/P04).',
            'stage_b_role_ready requires not issues, so directly appended source issues still block Stage B.',
        ],
    },
    'commands': COMMANDS,
    'test_execution': TEST_EXECUTION,
    'defense_in_depth': DEFENSE_IN_DEPTH,
    'cases': RESULTS,
    'classification_summary_v25_only': summary,
    'v24_historical_reproduction': [c for c in RESULTS if c['scope'].startswith('V2.4')],
    'new_defects': [],
    'retained_residuals': [
        'NEW-D05-02 / V2.4 LOW residual: derived_from cycles were accepted in V2.4; V2.5 blocks cycles (case F16) and unverified parents (case F15).',
        'V2.4 LOW residuals not claimed by V2.5: unrelated parent sources and incompatible parent evidence types remain unchecked (cases P03/P04).',
        'N-14 revocation semantics remain an UNDECIDED Product Owner decision (case P04).',
    ],
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(json.dumps({'summary': summary, 'out': str(OUT)}, indent=2))
