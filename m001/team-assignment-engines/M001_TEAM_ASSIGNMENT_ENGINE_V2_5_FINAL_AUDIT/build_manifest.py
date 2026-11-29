#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Deterministic SHA-256 manifest of all final-audit deliverables and evidence."""
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
MANIFEST=ROOT/'SHA256_MANIFEST.json'
SKIP={'__pycache__','mutants','disposable_v24','disposable_v25'}


def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda: f.read(1<<20),b''): h.update(c)
    return h.hexdigest().upper()


files={}
for p in sorted(ROOT.rglob('*')):
    if not p.is_file() or p==MANIFEST or p.suffix=='.pyc': continue
    if any(x in SKIP for x in p.relative_to(ROOT).parts): continue
    files[p.relative_to(ROOT).as_posix()]=sha(p)
payload={'package':'M001_TEAM016_FINAL_AUDIT','mission':'M001-TEAM-016','date':'2026-11-29',
         'algorithm':'SHA-256','self_excluded':True,'excluded':sorted(SKIP)+['SHA256_MANIFEST.json','*.pyc'],
         'file_count':len(files),'files':dict(sorted(files.items()))}
MANIFEST.write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8')
print('manifest files:',len(files))
