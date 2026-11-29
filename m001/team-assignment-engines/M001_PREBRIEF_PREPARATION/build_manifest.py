#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Deterministic SHA-256 manifest for pre-brief preparation deliverables."""
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
M=ROOT/'SHA256_MANIFEST.json'


def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda: f.read(1<<20),b''): h.update(c)
    return h.hexdigest().upper()


files={}
for p in sorted(ROOT.rglob('*')):
    if not p.is_file() or p==M or p.suffix=='.pyc': continue
    files[p.relative_to(ROOT).as_posix()]=sha(p)
payload={'package':'M001_PREBRIEF_PREPARATION','mission':'MISSION 001','date':'2026-11-29',
         'algorithm':'SHA-256','self_excluded':True,'file_count':len(files),
         'files':dict(sorted(files.items()))}
M.write_text(json.dumps(payload,indent=2)+'\n',encoding='utf-8')
print('manifest files:',len(files))
