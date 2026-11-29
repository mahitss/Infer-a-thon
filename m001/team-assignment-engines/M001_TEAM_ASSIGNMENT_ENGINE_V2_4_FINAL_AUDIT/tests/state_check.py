#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read-only current-state and authorization-boundary verification."""
import hashlib, importlib.util, json, re, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
V24 = Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_4')
spec = importlib.util.spec_from_file_location('audit_v24', V24/'engine'/'validator.py')
V = importlib.util.module_from_spec(spec); spec.loader.exec_module(V)
P, S = V.load_policy(), V.load_schema()
path = V24/'state'/'current_assignment_state.json'
before = hashlib.sha256(path.read_bytes()).hexdigest().upper()
st = V.load_json_strict(path); r = V.validate_state(st, P, S)
checks=[]
def chk(n,ok,d=''): checks.append({'check':n,'pass':bool(ok),'detail':str(d)})
expected={'RESEARCH_OWNER':'ACCEPTED_IN_CONVERSATION','MODERATOR':'UNASSIGNED','NOTE_TAKER':'UNASSIGNED',
          'DATA_CUSTODIAN':'UNASSIGNED','ANALYST':'UNASSIGNED','CONTINUE_STOP_OWNER':'UNASSIGNED'}
for role,exp in expected.items(): chk('role_'+role, st['roles'][role]['state']==exp, st['roles'][role]['state'])
chk('ro_not_formal', st['roles']['RESEARCH_OWNER']['state']!='FORMALLY_APPOINTED')
chk('ro_formal_false', st['roles']['RESEARCH_OWNER']['formal']['formally_appointed'] is False)
chk('ro_no_candidate', st['roles']['RESEARCH_OWNER']['candidate_ref'] is None)
chk('no_cs_inference', st['roles']['CONTINUE_STOP_OWNER']['state']=='UNASSIGNED')
chk('empty_registries', all(not st.get(k) for k in ('candidates','sources','aliases','evidence','appointments','combination_approvals')))
chk('topology_proposed', st['topology']['status']=='PROPOSED')
chk('governance', st['governance']=={'m001_status':'OPEN','m002_status':'UNAUTHORIZED','recruitment':'UNAUTHORIZED','field_validation':'NOT_STARTED'})
chk('stage_b_not_ready', r.stage_b_role_ready is False)
chk('recruitment_no', r.recruitment_authorized is False)
chk('field_validation_no', r.field_validation_authorized is False)
valid=V.load_json_strict(V24/'tests'/'fixtures'/'valid_four_person.json'); rv=V.validate_state(valid,P,S)
chk('passing_staffing_no_auth', rv.stage_b_role_ready and not rv.recruitment_authorized and not rv.field_validation_authorized)
src=(V24/'engine'/'validator.py').read_text(encoding='utf-8')+(V24/'cli'/'validate.py').read_text(encoding='utf-8')
code='\n'.join(l.split('#')[0] for l in src.splitlines() if not l.strip().startswith(('"""','*','#')))
chk('no_positive_grant', not re.search(r'recruitment_authorized\s*=\s*True|field_validation_authorized\s*=\s*True',code))
chk('state_immutable', before==hashlib.sha256(path.read_bytes()).hexdigest().upper())
cp=subprocess.run([sys.executable,str(V24/'cli'/'validate.py'),'--state',str(path)],cwd=str(V24),capture_output=True,text=True)
chk('cli_controlled', cp.returncode==1 and cp.stderr=='' and 'Traceback' not in cp.stdout)
out={'checks':checks,'pass':sum(1 for c in checks if c['pass']),'fail':sum(1 for c in checks if not c['pass']),
     'cli_exit':cp.returncode,'cli_stderr':cp.stderr}
(HERE/'tests'/'results'/'state_check.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print('STATE/BOUNDARY',out['pass'],'PASS /',out['fail'],'FAIL')
for c in checks:
    if not c['pass']: print('FAIL',c['check'],c['detail'])
