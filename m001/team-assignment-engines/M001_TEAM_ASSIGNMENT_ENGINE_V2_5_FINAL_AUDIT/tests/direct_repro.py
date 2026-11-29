#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Auditor's own direct V2.4-vs-V2.5 reproduction of NEW-D05-01."""
import copy, hashlib, importlib.util, json
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
VERSIONS={
 'V24':Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_4'),
 'V25':Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_5'),
}


def load(tag, root):
    spec=importlib.util.spec_from_file_location('v_'+tag, root/'engine'/'validator.py')
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def attack(m, root):
    P=m.load_policy(root/'policy'/'role_constraints.json')
    S=m.load_schema(root/'schemas'/'team_assignment.schema.json')
    st=m.load_json_strict(root/'tests'/'fixtures'/'valid_four_person.json')
    original=st['evidence']['e-po-C-P1-RESEARCH_OWNER']
    sid=original['source_id']
    content=st['sources'][sid]['content']
    new_sid='src-auditor-second-id'
    st['sources'][new_sid]={'source_id':new_sid,'content':content,
        'content_hash':hashlib.sha256(content.encode()).hexdigest().upper(),
        'authored_at':st['sources'][sid]['authored_at']}
    clone=copy.deepcopy(original)
    clone['evidence_id']='e-auditor-clone'
    clone['source_id']=new_sid; clone['source_ref']=new_sid
    clone['content_hash']=st['sources'][new_sid]['content_hash']
    clone['subject']='C-P2:MODERATOR'; clone['role']='MODERATOR'; clone['appointment_ref']='C-P2:MODERATOR'
    st['evidence']['e-auditor-clone']=clone
    r=m.validate_state(st,P,S)
    return {'stage_b_role_ready':r.stage_b_role_ready,
            'codes':sorted(set(i.code for i in r.issues)),
            'blocking_errors':len(r.errors)}


out={tag:attack(load(tag,root),root) for tag,root in VERSIONS.items()}
(HERE/'tests'/'results'/'direct_repro.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print(json.dumps(out,indent=2))
