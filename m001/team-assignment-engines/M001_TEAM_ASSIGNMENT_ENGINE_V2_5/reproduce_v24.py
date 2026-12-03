#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Reproduce NEW-D05-01 against a disposable V2.4 copy (read-only original)."""
import copy, hashlib, importlib.util, json, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent
V24 = Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_4')
DST = ROOT/'tests'/'disposable_v24'
if DST.exists(): shutil.rmtree(DST)
DST.mkdir(parents=True)
for rel in ('engine','policy','schemas','tests'):
    src = V24/rel
    if src.is_dir():
        shutil.copytree(src, DST/rel, ignore=shutil.ignore_patterns('__pycache__','mutants'))
    elif src.is_file():
        shutil.copy2(src, DST/rel)

spec = importlib.util.spec_from_file_location('v24_vulnerable', DST/'engine'/'validator.py')
V = importlib.util.module_from_spec(spec); spec.loader.exec_module(V)
P, S = V.load_policy(DST/'policy'/'role_constraints.json'), V.load_schema(DST/'schemas'/'team_assignment.schema.json')
BASE = V.load_json_strict(DST/'tests'/'fixtures'/'valid_four_person.json')

st = copy.deepcopy(BASE)
original = st['evidence']['e-po-C-P1-RESEARCH_OWNER']
original_sid = original['source_id']
content = st['sources'][original_sid]['content']
# 1-2: existing source with immutable bytes and recorded digest.
recorded_digest = st['sources'][original_sid]['content_hash']
assert recorded_digest == hashlib.sha256(content.encode()).hexdigest().upper()
# 3-4: second source_id with identical bytes and matching digest.
new_sid = 'src-new-alias'
st['sources'][new_sid] = {'source_id': new_sid, 'content': content,
                          'content_hash': hashlib.sha256(content.encode()).hexdigest().upper(),
                          'authored_at': st['sources'][original_sid]['authored_at']}
# 5: change attribution to another candidate/subject/role/appointment.
clone = copy.deepcopy(original)
clone['evidence_id'] = 'e-clone-repro'
clone['source_id'] = new_sid
clone['source_ref'] = new_sid
clone['subject'] = 'C-P2:MODERATOR'
clone['role'] = 'MODERATOR'
clone['appointment_ref'] = 'C-P2:MODERATOR'
st['evidence']['e-clone-repro'] = clone
# 6: normal validation path.
r = V.validate_state(st, P, S)
out = {'source_id_original': original_sid, 'source_id_second': new_sid,
       'bytes_identical': st['sources'][new_sid]['content'] == content,
       'digest_matches': st['sources'][new_sid]['content_hash'] == recorded_digest,
       'stage_b_role_ready': r.stage_b_role_ready,
       'codes': sorted(set(i.code for i in r.issues)),
       'blocking_errors': len(r.errors),
       'vulnerable_function': 'source_registry_check / evidence clone guard (source_key = (source_id, content_hash))',
       'root_cause': 'clone detection keyed on mutable source_id, so a new id with identical bytes creates a new source identity'}
(ROOT/'tests'/'results'/'reproduction_v24.json').write_text(json.dumps(out, indent=2)+'\n', encoding='utf-8')
print(json.dumps(out, indent=2))
