from pathlib import Path
v = 'SIX FINDINGS REMEDIATED' + chr(0x2014) + ' READY FOR INDEPENDENT VERIFICATION'
for name in ('M001_V2_4_REMEDIATION_REPORT.md', 'M001_V2_4_AUDIT.md'):
    p = Path(__file__).resolve().parent / name
    p.write_text(p.read_text(encoding='utf-8').replace('VERDICT_PLACEHOLDER', v), encoding='utf-8')
print('verdict set')
