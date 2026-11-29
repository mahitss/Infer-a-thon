from pathlib import Path
p = Path(__file__).resolve().parent/'tests'/'mutation'/'mutation_harness_v24.py'
s = p.read_text(encoding='utf-8')
old = """    ('M4_ID07_alias_check_removed',
     "    out = {}\\n    for aid, rec in aliases.items():",
     "    out = {}\\n    for aid, rec in {} if False else aliases.items():"),"""
new = """    ('M4_ID07_alias_check_removed',
     "def alias_registry_check(aliases, evidence, candidates, issues):",
     "def alias_registry_check(aliases, evidence, candidates, issues):\\n    return {}"),"""
assert old in s
p.write_text(s.replace(old, new), encoding='utf-8')
print('M4 patched to bypass alias validation')
