#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""V2.3 canary for D-01/D-02/D-03; imports validator from --root only."""
import argparse, sys
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); args = ap.parse_args()
root = Path(args.root)
sys.path.insert(0, str(root))
from engine.validator import load_json_strict, load_policy, load_schema, validate_state  # noqa: E402
P = load_policy(root / 'policy' / 'role_constraints.json')
S = load_schema(root / 'schemas' / 'team_assignment.schema.json')
F = root / 'tests' / 'fixtures'


def v(name):
    r = validate_state(load_json_strict(F / name), P, S)
    return r, set(i.code for i in r.issues)


checks = []
def add(cid, claim, ok, detail=''):
    checks.append((cid, claim, bool(ok), detail))

r, c = v('valid_four_person.json')
add('C00', 'valid state passes', r.stage_b_role_ready and not c)
r, c = v('d01_appointment_other_candidate.json')
add('C01', 'other-candidate appointment rejected',
    not r.stage_b_role_ready and 'E-APPOINTMENT-IDENTITY-MISMATCH' in c)
r, c = v('d01_formal_evidence_other_appointment.json')
add('C02', 'formal evidence for other appointment rejected',
    not r.stage_b_role_ready and 'E-FORMAL-EVIDENCE-APPOINTMENT' in c)
r, c = v('d02_basis_mark_only.json')
add('C03', 'mark-only basis rejected',
    not r.stage_b_role_ready and 'E-DECISION-EVIDENCE-EMPTY' in c)
r, c = v('d02_basis_indic_conjunct.json')
add('C04', 'meaningful Indic conjunct accepted', r.stage_b_role_ready and not c)
r, c = v('d03_duplicate_changed_role.json')
add('C05', 'duplicate with changed role rejected',
    not r.stage_b_role_ready and 'E-EVIDENCE-DUPLICATE' in c)
r, c = v('d03_unknown_role.json')
add('C06', 'unknown evidence role rejected',
    not r.stage_b_role_ready and 'E-EVIDENCE-ROLE-INVALID' in c)

for cid, claim, ok, detail in checks:
    print('%s %s %s | %s' % ('PASS' if ok else 'FAIL', cid, claim, detail))
print('CANARY_PASS %d/%d' % (sum(1 for x in checks if x[2]), len(checks)))
sys.exit(0 if all(x[2] for x in checks) else 1)
