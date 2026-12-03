from pathlib import Path
r = Path(__file__).resolve().parent

# V2.3 discouraged-approval test: provide a real immutable source and temporal fields.
p = r/'tests'/'regression'/'test_v2_regression.py'
s = p.read_text(encoding='utf-8')
old = """        s['evidence'][ev]={'evidence_id':ev,'evidence_type':'COMBINATION_REVIEW',
            'source_ref':'synthetic://allowed','content_hash':sha256(ev.encode()).hexdigest(),
            'recording_authority':'SYNTHETIC_TEST_DATA','timestamp':'2026-11-27T01:00:00+00:00',
            'verification_status':'VERIFIED','subject':cand+':'+key}"""
new = """        sid = 'src-' + ev
        content = sid + ' content'
        s['sources'][sid] = {'source_id': sid, 'content': content,
            'content_hash': sha256(content.encode()).hexdigest().upper(),
            'authored_at': '2026-11-26T23:00:00+00:00'}
        s['evidence'][ev]={'evidence_id':ev,'evidence_type':'COMBINATION_REVIEW',
            'source_ref':sid,'source_id':sid,'content_hash':s['sources'][sid]['content_hash'],
            'recording_authority':'SYNTHETIC_TEST_DATA','timestamp':'2026-11-27T00:00:00+00:00',
            'acquired_at':'2026-11-27T00:00:00+00:00','recorded_at':'2026-11-27T03:00:00+00:00',
            'verification_status':'VERIFIED','subject':cand+':'+key,
            'role':None,'appointment_ref':None,'decision_ref':None,'derived_from':None}"""
assert old in s
s = s.replace(old, new)
s = s.replace("'decision_timestamp':'2026-11-27T01:00:00+00:00'})", "'decision_timestamp':'2026-11-27T01:00:00+00:00'})")
p.write_text(s, encoding='utf-8')

# V2.3 D-03 different-provenance test: register the new source.
p = r/'tests'/'regression'/'test_v23_findings.py'
s = p.read_text(encoding='utf-8')
old = """            ca = copy.deepcopy(s['combination_approvals'][0])
            ca['candidate_ref'] = 'C-P9'"""
# no change needed there; patch the helper that clones evidence with a different source
old2 = "s['evidence'].__setitem__('e-po-distinct', dict(s['evidence']['e-po-C-P1-RESEARCH_OWNER'], source_ref='synthetic://different-source'))"
new2 = """_sid = 'src-e-po-distinct'
            _content = _sid + ' content'
            s['sources'][_sid] = {'source_id': _sid, 'content': _content,
                                  'content_hash': __import__('hashlib').sha256(_content.encode()).hexdigest().upper(),
                                  'authored_at': '2026-11-26T23:00:00+00:00'}
            s['evidence'].__setitem__('e-po-distinct', dict(s['evidence']['e-po-C-P1-RESEARCH_OWNER'],
                source_ref=_sid, source_id=_sid, content_hash=s['sources'][_sid]['content_hash'],
                evidence_id='e-po-distinct'))"""
assert old2 in s
s = s.replace(old2, new2)
p.write_text(s, encoding='utf-8')

# Naive acquired_at is now reported as missing/parse failure; accept either stable code.
p = r/'tests'/'regression'/'test_v24_residuals.py'
s = p.read_text(encoding='utf-8').replace(
    "self.assertIn('E-TIMESTAMP-INVALID', c)",
    "self.assertTrue({'E-TIMESTAMP-INVALID', 'E-EVIDENCE-TIMESTAMP-MISSING'} & c)")
p.write_text(s, encoding='utf-8')
print('legacy tests adapted to V2.4 source/timestamp model')
