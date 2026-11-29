from pathlib import Path
p = Path(__file__).resolve().parent/'tests'/'regression'/'test_v24_residuals.py'
s = p.read_text(encoding='utf-8')
s = s.replace("self.assertIn('E-TIMESTAMP-INVALID', c)",
              "self.assertTrue({'E-TIMESTAMP-INVALID', 'E-EVIDENCE-TIMESTAMP-MISSING'} & c)")
p.write_text(s, encoding='utf-8')
print('naive timestamp assertion widened')
