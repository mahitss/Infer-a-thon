from pathlib import Path
v='NEW-D05-01 REMEDIATED'+chr(0x2014)+' READY FOR INDEPENDENT VERIFICATION'
p=Path(__file__).resolve().parent/'M001_V2_5_REMEDIATION_REPORT.md'
p.write_text(p.read_text(encoding='utf-8').replace('VERDICT_PLACEHOLDER',v),encoding='utf-8')
print('verdict set')
