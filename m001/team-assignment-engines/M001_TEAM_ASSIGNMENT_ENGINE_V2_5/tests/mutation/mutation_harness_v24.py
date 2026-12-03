#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Controlled mutations for the six V2.4 remediations (disposable copies only)."""
import json, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
MUT = ROOT/'tests'/'mutation'/'mutants'
CANARY = ROOT/'tests'/'mutation'/'canary_v24.py'
if MUT.exists(): shutil.rmtree(MUT)
MUT.mkdir(parents=True)

MUTANTS = [
    ('M1_EVID03_hash_check_removed',
     "            if rec.get('content_hash') != source.get('content_hash'):",
     "            if False and rec.get('content_hash') != source.get('content_hash'):"),
    ('M2_EVID06_stale_check_removed',
     "            elif not (authored <= acquired <= recorded):",
     "            elif False and not (authored <= acquired <= recorded):"),
    ('M3_ID02_collision_check_removed',
     "            if prior is not None and prior != ref:",
     "            if False and prior is not None and prior != ref:"),
    ('M4_ID07_alias_check_removed',
     "def alias_registry_check(aliases, evidence, candidates, issues):",
     "def alias_registry_check(aliases, evidence, candidates, issues):\n    return {}"),
    ('M5_D04_glyphless_check_removed',
     "               and ch not in GLYPLESS_CODEPOINTS for ch in value)",
     "               for ch in value)"),
    ('M6_D05_clone_check_removed',
     "            if source_key in seen_sources and not rec.get('derived_from'):",
     "            if False and source_key in seen_sources and not rec.get('derived_from'):"),
]
rows = []
base = subprocess.run([sys.executable, str(CANARY), '--root', str(ROOT)], capture_output=True, text=True)
for name, old, new in MUTANTS:
    dst = MUT/name; dst.mkdir(parents=True)
    for rel in ('engine', 'policy', 'schemas', 'tests'):
        src = ROOT/rel
        if src.is_dir():
            shutil.copytree(src, dst/rel, ignore=shutil.ignore_patterns('__pycache__','mutants'))
        elif src.is_file():
            shutil.copy2(src, dst/rel)
    p = dst/'engine'/'validator.py'
    text = p.read_text(encoding='utf-8')
    if old not in text:
        rows.append({'mutation':name,'detected':False,'error':'patch target absent','exit':None})
        continue
    p.write_text(text.replace(old,new,1), encoding='utf-8')
    cp = subprocess.run([sys.executable,str(CANARY),'--root',str(dst)],capture_output=True,text=True)
    rows.append({'mutation':name,'detected':cp.returncode!=0,'exit':cp.returncode,
                 'output':cp.stdout.strip(),'error':''})
summary={'baseline_exit':base.returncode,'baseline_output':base.stdout.strip(),
         'total':len(rows),'detected':sum(1 for r in rows if r['detected']),
         'survived':[r['mutation'] for r in rows if not r['detected']],'mutants':rows}
(ROOT/'tests'/'results'/'mutation_results.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
print('BASELINE_EXIT',base.returncode)
print('DETECTED %d/%d'%(summary['detected'],summary['total']))
for r in rows: print('%s %s exit=%s'%('DETECTED' if r['detected'] else 'SURVIVED',r['mutation'],r['exit']))
