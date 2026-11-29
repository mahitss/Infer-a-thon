import os, shutil, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
V25=Path(r'C:\Users\pc\AppData\Local\Temp\opencode\M001_TEAM_ASSIGNMENT_ENGINE_V2_5')
root=HERE/'analysis'/'diag_mut'
if root.exists(): shutil.rmtree(root)
root.mkdir(parents=True)
for rel in ('engine','policy','schemas','tests/regression','tests/fixtures'):
    s=V25/rel; d=root/rel; d.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(s,d,ignore=shutil.ignore_patterns('__pycache__','*.pyc','mutants'))
print('files:',sorted(p.name for p in (root/'tests'/'regression').iterdir()))
env=dict(os.environ); env['PYTHONDONTWRITEBYTECODE']='1'
cp=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests/regression','-p','test_*.py','-v'],
                  cwd=str(root),env=env,capture_output=True,text=True,encoding='utf-8')
print('summary:',[l for l in cp.stderr.splitlines() if l.startswith('Ran ') or l.startswith('OK') or l.startswith('FAILED')])
import re
marks=[l for l in cp.stderr.splitlines() if re.search(r'\.\.\. (ok|FAIL|ERROR|skipped)',l)]
print('marker lines:',len(marks))
from collections import Counter
print('marker kinds:',Counter(re.search(r'\.\.\. (ok|FAIL|ERROR|skipped)',l).group(1) for l in marks))
dups={k:v for k,v in Counter(marks).items() if v>1}
print('duplicate marker lines:',len(dups))
for k,v in list(dups.items())[:12]: print('DUP',v,k)
shutil.rmtree(root,ignore_errors=True)
