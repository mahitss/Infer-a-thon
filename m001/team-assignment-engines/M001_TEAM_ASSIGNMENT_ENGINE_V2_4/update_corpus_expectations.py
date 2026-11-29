from pathlib import Path
p = Path(__file__).resolve().parent/'tests'/'independent'/'independent_adversarial_v21.py'
s = p.read_text(encoding='utf-8')
s = s.replace("'BLOCK', ['E-EVIDENCE-HASH'])", "'BLOCK', ['E-EVIDENCE-HASH', 'E-SOURCE-HASH-MISMATCH'])")
s = s.replace("'BLOCK', ['E-EVIDENCE-STALE'])", "'BLOCK', ['E-EVIDENCE-STALE', 'E-EVIDENCE-TIMESTAMP-MISMATCH'])")
s = s.replace("'BLOCK', ['E-CANDIDATE-NORMALIZATION'])",
              "'BLOCK', ['E-CANDIDATE-NORMALIZATION', 'E-CANDIDATE-IDENTITY-COLLISION'])")
s = s.replace("'BLOCK', ['E-IDENTITY-ALIAS'])",
              "'BLOCK', ['E-IDENTITY-ALIAS', 'E-COMBINATION-APPROVAL-MISSING', 'E-ACCEPTANCE-APPOINTMENT'])")
p.write_text(s, encoding='utf-8')
print('corpus expectations updated for V2.4 stable codes')
