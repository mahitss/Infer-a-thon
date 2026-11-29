#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""V2.5 canary for immutable source identity and attribution."""
import argparse, sys
from pathlib import Path
ap=argparse.ArgumentParser(); ap.add_argument('--root',required=True); args=ap.parse_args()
root=Path(args.root); sys.path.insert(0,str(root))
from engine.validator import load_json_strict,load_policy,load_schema,validate_state  # noqa: E402
P=load_policy(root/'policy'/'role_constraints.json'); S=load_schema(root/'schemas'/'team_assignment.schema.json')
F=root/'tests'/'fixtures'


def v(name):
    r=validate_state(load_json_strict(F/name),P,S); return r,set(i.code for i in r.issues)

checks=[]
def add(cid,claim,ok,detail=''): checks.append((cid,claim,bool(ok),detail))
r,c=v('valid_four_person.json'); add('C00','valid state passes',r.stage_b_role_ready and not c)
r,c=v('v25_same_bytes_new_source_other_candidate.json')
add('C01','duplicate content under new source id rejected',
    not r.stage_b_role_ready and 'E-SOURCE-CONTENT-DUPLICATE' in c)
r,c=v('v25_unapproved_shared_source.json')
add('C02','cross-candidate attribution rejected',
    not r.stage_b_role_ready and 'E-SOURCE-ATTRIBUTION-MISMATCH' in c)
r,c=v('v25_legitimate_derived_association.json')
add('C03','legitimate derived association passes',r.stage_b_role_ready and not c)
for cid,claim,ok,d in checks: print('%s %s %s | %s'%('PASS' if ok else 'FAIL',cid,claim,d))
print('CANARY_PASS %d/%d'%(sum(1 for x in checks if x[2]),len(checks)))
sys.exit(0 if all(x[2] for x in checks) else 1)
