#!/usr/bin/env python
import json
from pathlib import Path
p = Path(__file__).resolve().parent/'M001_FINAL_DEFECT_REGISTER.json'
d = json.loads(p.read_text(encoding='utf-8'))
d['new_findings'] = [
    {'id':'NEW-D05-01','severity':'MEDIUM','status':'OPEN','finding':'D-05',
     'source':'engine/validator.py:559-564',
     'title':'Clone detection keyed on source_id allows identical bytes under a new source id',
     'evidence':'independently reproduced: new source id with identical content/digest, relabelled subject, stage_b_role_ready=True, zero issues',
     'recommendation':'key clone detection on a source-content invariant independent of source_id; retain derived_from as explicit multi-association escape'},
    {'id':'NEW-D05-02','severity':'LOW','status':'OPEN','finding':'D-05',
     'title':'Cyclic and self-referential derived_from accepted'},
    {'id':'NEW-ID07-01','severity':'LOW','status':'OPEN','finding':'ID-07',
     'title':'Combination-review evidence subject not resolved through alias map'},
    {'id':'NEW-EVID03-01','severity':'LOW','status':'OPEN','finding':'EVID-03',
     'title':'UnicodeEncodeError on surrogate-containing source content'},
    {'id':'NEW-EVID03-02','severity':'LOW','status':'OPEN','finding':'EVID-03',
     'title':'Dangling source_ref tolerated when source_id present'},
    {'id':'NEW-EVID06-01','severity':'LOW','status':'OPEN','finding':'EVID-06',
     'title':'timestamp/acquired_at compared as strings, not UTC instants'},
]
d['top_level_note'] = ('All six canonical V2.4 reproductions verified secure. Auditor-authored probes '
                       'found six new residuals (1 MEDIUM, 5 LOW). N-10/N-13/N-14 remain UNDECIDED '
                       'Product Owner decisions. Stage B NOT READY.')
p.write_text(json.dumps(d, indent=2)+'\n', encoding='utf-8')
print('register updated with', len(d['new_findings']), 'new findings')
