#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read-only SHA-256 baseline of preserved workspaces and repo."""
import hashlib, json, subprocess
from pathlib import Path
P = r'C:\Users\pc\AppData\Local\Temp\opencode'
ROOTS = {
    'V1': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE',
    'V2': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2',
    'V21': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_1',
    'V22': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_2',
    'V23': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_3',
    'V24': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_4',
    'V2_AUDIT': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_AUDIT',
    'V2_REAUDIT': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_REAUDIT',
    'V21_FOLLOWUP': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_1_FOLLOWUP',
    'V22_TARGETED': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_2_TARGETED_AUDIT',
    'V23_FINAL': Path(P) / 'M001_TEAM_ASSIGNMENT_ENGINE_V2_3_FINAL_AUDIT',
    'PUBLICATION_AUDIT': Path(P) / 'M001_PUBLICATION_AUDIT',
}
REPO = Path(r'C:\Users\pc\OneDrive\Desktop\Infer-a-Thon')
OUT = Path(__file__).resolve().parent / 'BASELINE_START.json'
SKIP = {'__pycache__', 'mutants', 'independent_mutants',
        'disposable_v2', 'disposable_v21', 'disposable_v22', 'disposable_v23', 'disposable_v24'}


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest().upper()


def tree(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p.suffix != '.pyc' and not any(x in SKIP for x in p.relative_to(root).parts)}


data = {k: {'root': str(v), 'files': tree(v)} for k, v in ROOTS.items()}
data['repository'] = {
    'head': subprocess.run(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(),
    'status': subprocess.run(['git', '-C', str(REPO), 'status', '--porcelain'], capture_output=True, text=True).stdout.strip(),
}
OUT.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
for k in ROOTS:
    print(k, len(data[k]['files']), 'files')
print('HEAD', data['repository']['head'], 'clean:', data['repository']['status'] == '')
for k in ('V23', 'V24'):
    print(k + ' validator', data[k]['files']['engine/validator.py'])
