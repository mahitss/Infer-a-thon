#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""V2.4 canary for the six residual remediations."""
import argparse, sys
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); args = ap.parse_args()
root = Path(args.root)
sys.path.insert(0, str(root))
from engine.validator import load_json_strict, load_policy, load_schema, validate_state  # noqa: E402
P = load_policy(root/'policy'/'role_constraints.json')
S = load_schema(root/'schemas'/'team_assignment.schema.json')
F = root/'tests'/'fixtures'


def v(name):
    r = validate_state(load_json_strict(F/name), P, S)
    return r, set(i.code for i in r.issues)


checks = []
def add(cid, claim, ok, detail=''):
    checks.append((cid, claim, bool(ok), detail))

r, c = v('valid_four_person.json')
add('C00', 'valid state passes', r.stage_b_role_ready and not c)
r, c = v('ev03_stale_hash.json')
add('C01', 'stale source hash rejected', not r.stage_b_role_ready and 'E-SOURCE-HASH-MISMATCH' in c)
r, c = v('ev06_acquired_before_authored.json')
add('C02', 'stale evidence timestamp rejected', not r.stage_b_role_ready and 'E-EVIDENCE-STALE' in c)
r, c = v('id02_nfc_nfd_collision.json')
add('C03', 'identity normalization collision rejected',
    not r.stage_b_role_ready and 'E-CANDIDATE-IDENTITY-COLLISION' in c)
r, c = v('id07_conflicting_alias.json')
add('C04', 'alias conflict rejected', not r.stage_b_role_ready and 'E-ALIAS-CONFLICT' in c)
r, c = v('d04_basis_115f.json')
add('C05', 'glyphless Hangul filler rejected',
    not r.stage_b_role_ready and 'E-DECISION-EVIDENCE-EMPTY' in c)
r, c = v('d05_clone_relabelled.json')
add('C06', 'relabelled evidence clone rejected', not r.stage_b_role_ready and 'E-EVIDENCE-CLONE' in c)

for cid, claim, ok, detail in checks:
    print('%s %s %s | %s' % ('PASS' if ok else 'FAIL', cid, claim, detail))
print('CANARY_PASS %d/%d' % (sum(1 for x in checks if x[2]), len(checks)))
sys.exit(0 if all(x[2] for x in checks) else 1)
