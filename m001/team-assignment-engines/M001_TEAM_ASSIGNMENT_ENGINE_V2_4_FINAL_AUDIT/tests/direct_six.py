#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Auditor's own direct checks against V2.4 (read-only, in-memory states)."""
import copy, importlib.util, json
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
V24 = Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_4')
spec = importlib.util.spec_from_file_location('direct_v24', V24/'engine'/'validator.py')
V = importlib.util.module_from_spec(spec); spec.loader.exec_module(V)
P, S = V.load_policy(), V.load_schema()
BASE = V.load_json_strict(V24/'tests'/'fixtures'/'valid_four_person.json')


def run(mutate=None):
    s = copy.deepcopy(BASE)
    if mutate: mutate(s)
    r = V.validate_state(s, P, S)
    return {'ready': r.stage_b_role_ready, 'codes': sorted(set(i.code for i in r.issues))}


cases = {
    'baseline': run(),
    'EVID03_stale_hash': run(lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('content_hash','0'*64)),
    'EVID03_source_substitution': run(lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('source_id','src-e-acc-C-P4-ANALYST')),
    'EVID06_stale': run(lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('acquired_at','2026-11-26T00:00:00+00:00')),
    'ID02_collision': run(lambda s: s['candidates'].__setitem__('C-P1-e\u0301', {'candidate_ref':'C-P1-e\u0301','active':True,'fixture_marker':'SYNTHETIC_TEST_DATA'})),
    'ID07_conflict': run(lambda s: s['aliases'].__setitem__('bad', {'alias_ref':'C-P1-alias','canonical_ref':'C-P2','evidence_id':'e-alias-C-P1-alias','active':True})),
    'D04_filler': run(lambda s: s['roles']['RESEARCH_OWNER']['approval'].__setitem__('basis','\u115f\u3164\u200b')),
    'D04_valid_hangul': run(lambda s: s['roles']['RESEARCH_OWNER']['approval'].__setitem__('basis','제품 소유자의 결정 문서 — 승인됨')),
    'D05_clone': run(lambda s: s['evidence'].__setitem__('clone', dict(s['evidence']['e-po-C-P1-RESEARCH_OWNER'], evidence_id='clone', subject='C-P2:MODERATOR', role='MODERATOR', appointment_ref='C-P2:MODERATOR'))),
}
(HERE/'tests'/'results'/'direct_six.json').write_text(json.dumps(cases,indent=2)+'\n',encoding='utf-8')
for k,v in cases.items(): print('%-28s ready=%-5s %s'%(k,v['ready'],v['codes'][:3]))
