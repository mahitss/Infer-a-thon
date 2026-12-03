from pathlib import Path
v='PASS'+chr(0x2014)+' NEW-D05-01 INDEPENDENTLY CLOSED'
p=Path(__file__).resolve().parent/'M001_V2_5_FINAL_INDEPENDENT_AUDIT.md'
p.write_text(p.read_text(encoding='utf-8').replace('VERDICT_PLACEHOLDER',v),encoding='utf-8')
print('verdict set')
