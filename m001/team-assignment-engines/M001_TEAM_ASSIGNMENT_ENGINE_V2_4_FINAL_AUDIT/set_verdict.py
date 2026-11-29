from pathlib import Path
v = 'CONDITIONAL PASS' + chr(0x2014) + ' TECHNICAL FIXES VERIFIED, HUMAN DECISIONS REMAIN'
for name in ('M001_V2_4_INDEPENDENT_VERIFICATION.md', 'M001_FINAL_DEFECT_REGISTER.json'):
    p = Path(__file__).resolve().parent/name
    s = p.read_text(encoding='utf-8').replace('VERDICT_PLACEHOLDER', v)
    if name.endswith('.json'):
        import json
        d = json.loads(s)
        d['verdict'] = v
        s = json.dumps(d, indent=2) + '\n'
    p.write_text(s, encoding='utf-8')
print('verdict set')
