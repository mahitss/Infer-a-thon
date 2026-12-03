# -*- coding: utf-8 -*-
"""V2.4 focused fixtures for EVID-03, EVID-06, ID-02, ID-07, D-04, D-05.
All candidate/source data is SYNTHETIC_TEST_DATA."""
import copy, hashlib, json
from pathlib import Path
D = Path(__file__).resolve().parent / 'tests' / 'fixtures'
BASE = json.loads((D / 'valid_four_person.json').read_text(encoding='utf-8'))
TS = '2026-11-27T00:00:00+00:00'
AUTHORED = '2026-11-26T23:00:00+00:00'


def save(name, mutate):
    s = copy.deepcopy(BASE)
    mutate(s)
    (D / name).write_text(json.dumps(s, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def add_evidence(s, eid, etype, subject, role='RESEARCH_OWNER', appointment_ref=None,
                 decision_ref=None, verified=True, acquired=TS):
    sid = 'src-' + eid
    content = sid + ' content'
    s['sources'][sid] = {'source_id': sid, 'content': content,
                         'content_hash': hashlib.sha256(content.encode()).hexdigest().upper(),
                         'authored_at': AUTHORED}
    s['evidence'][eid] = {
        'evidence_id': eid, 'evidence_type': etype, 'source_ref': sid, 'source_id': sid,
        'content_hash': s['sources'][sid]['content_hash'],
        'recording_authority': 'SYNTHETIC_TEST_DATA', 'timestamp': acquired,
        'acquired_at': acquired, 'recorded_at': '2026-11-27T03:00:00+00:00',
        'verification_status': 'VERIFIED' if verified else 'PENDING',
        'subject': subject, 'role': role,
        'appointment_ref': appointment_ref or subject, 'decision_ref': decision_ref,
        'revoked': False, 'revoked_at': None, 'derived_from': None,
    }
    return s['evidence'][eid]


# EVID-03 source hash integrity.
save('ev03_stale_hash.json',
     lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('content_hash', '0'*64))
def copied_hash(s):
    src = s['evidence']['e-acc-C-P1-RESEARCH_OWNER']
    src['content_hash'] = s['evidence']['e-acc-C-P4-ANALYST']['content_hash']
save('ev03_copied_hash.json', copied_hash)
def changed_source_content(s):
    sid = s['evidence']['e-acc-C-P1-RESEARCH_OWNER']['source_id']
    s['sources'][sid]['content'] = sid + ' TAMPERED content'
save('ev03_source_content_changed.json', changed_source_content)
save('ev03_source_substitution.json',
     lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('source_id', 'src-e-acc-C-P4-ANALYST'))
save('ev03_unknown_source.json',
     lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('source_id', 'src-DOES-NOT-EXIST'))
save('ev03_valid_source.json', lambda s: None)

# EVID-06 timestamp integrity.
save('ev06_acquired_before_authored.json',
     lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('acquired_at', '2026-11-26T00:00:00+00:00'))
save('ev06_recorded_before_acquired.json',
     lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('recorded_at', '2026-11-26T23:30:00+00:00'))
save('ev06_missing_timestamps.json',
     lambda s: [s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__(k, None) for k in ('acquired_at','recorded_at')])
save('ev06_naive_timestamp.json',
     lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('acquired_at', '2026-11-27T00:00:00'))
def equivalent_offsets(s):
    e = s['evidence']['e-acc-C-P1-RESEARCH_OWNER']
    e['acquired_at'] = '2026-11-27T05:30:00+05:30'
    e['timestamp'] = e['acquired_at']
save('ev06_equivalent_offsets.json', equivalent_offsets)
save('ev06_timestamp_mismatch.json',
     lambda s: s['evidence']['e-acc-C-P1-RESEARCH_OWNER'].__setitem__('timestamp', '2026-11-27T01:00:00+00:00'))
save('ev06_combination_before_acquisition.json',
     lambda s: s['combination_approvals'][0].__setitem__('decision_timestamp', '2026-11-26T23:30:00+00:00'))
save('ev06_valid_timestamps.json', lambda s: None)

# ID-02 identity collision.
def add_candidate(s, ref):
    s['candidates'][ref] = {'candidate_ref': ref, 'active': True, 'fixture_marker': 'SYNTHETIC_TEST_DATA'}
def nfc_nfd(s):
    add_candidate(s, 'C-P-e\u0301')
    add_candidate(s, 'C-P-\u00e9')
save('id02_nfc_nfd_collision.json', nfc_nfd)
def fullwidth(s):
    add_candidate(s, 'C-P１')
save('id02_compatibility_collision.json', fullwidth)
def case_variant(s):
    add_candidate(s, 'c-p1')
save('id02_case_collision.json', case_variant)
def zwsp_variant(s):
    add_candidate(s, 'C-P1\u200b')
save('id02_zerowidth_variant.json', zwsp_variant)
def international(s):
    add_candidate(s, '候选人-1')
save('id02_valid_international.json', international)
def confusable(s):
    add_candidate(s, 'С-Р1')  # Cyrillic lookalikes
save('id02_confusable_lookalike.json', confusable)

# ID-07 aliases.
def alias_ok(s):
    add_evidence(s, 'e-alias-C-P1-alias', 'IDENTITY_ALIAS', 'C-P1', 'RESEARCH_OWNER', 'C-P1:RESEARCH_OWNER',
                 'alias-decision-1')
    s['aliases']['C-P1-alias'] = {'alias_ref': 'C-P1-alias', 'canonical_ref': 'C-P1',
                                  'evidence_id': 'e-alias-C-P1-alias', 'active': True}
    s['roles']['RESEARCH_OWNER']['candidate_ref'] = 'C-P1-alias'
    for a in s['appointments']:
        if a['role'] == 'RESEARCH_OWNER':
            a['candidate_ref'] = 'C-P1-alias'
save('id07_valid_alias.json', alias_ok)
def alias_conflict(s):
    alias_ok(s)
    s['aliases']['C-P1-alias2'] = {'alias_ref': 'C-P1-alias', 'canonical_ref': 'C-P2',
                                   'evidence_id': 'e-alias-C-P1-alias', 'active': True}
save('id07_conflicting_alias.json', alias_conflict)
def alias_unverified(s):
    alias_ok(s)
    s['evidence']['e-alias-C-P1-alias']['verification_status'] = 'PENDING'
save('id07_unverified_alias.json', alias_unverified)
def alias_split(s):
    add_candidate(s, 'C-P1-alias-a'); add_candidate(s, 'C-P1-alias-b')
    for aid in ('C-P1-alias-a', 'C-P1-alias-b'):
        add_evidence(s, 'e-alias-' + aid, 'IDENTITY_ALIAS', 'C-P1', 'RESEARCH_OWNER',
                     'C-P1:RESEARCH_OWNER', 'alias-decision-' + aid)
        s['aliases'][aid] = {'alias_ref': aid, 'canonical_ref': 'C-P1',
                             'evidence_id': 'e-alias-' + aid, 'active': True}
    s['roles']['RESEARCH_OWNER']['candidate_ref'] = 'C-P1-alias-a'
    s['roles']['CONTINUE_STOP_OWNER']['candidate_ref'] = 'C-P1-alias-b'
    s['appointments'] = [a for a in s['appointments'] if a['role'] not in ('RESEARCH_OWNER','CONTINUE_STOP_OWNER')]
    s['appointments'].append({'candidate_ref':'C-P1-alias-a','role':'RESEARCH_OWNER','state':'FORMALLY_APPOINTED'})
    s['appointments'].append({'candidate_ref':'C-P1-alias-b','role':'CONTINUE_STOP_OWNER','state':'FORMALLY_APPOINTED'})
def alias_split_no_approval(s):
    alias_split(s)
    s['combination_approvals'] = []
save('id07_alias_split_requires_approval.json', alias_split_no_approval)
save('id07_unknown_alias.json',
     lambda s: s['roles']['RESEARCH_OWNER'].__setitem__('candidate_ref', 'C-UNKNOWN-ALIAS'))

# D-04 Hangul fillers.
for tag, value in (('115f','\u115f'), ('1160','\u1160'), ('3164','\u3164'), ('ffa0','\uffa0')):
    save('d04_basis_' + tag + '.json',
         lambda s, v=value: s['roles']['RESEARCH_OWNER']['approval'].__setitem__('basis', v*5))
save('d04_basis_mixed.json',
     lambda s: s['roles']['RESEARCH_OWNER']['approval'].__setitem__('basis', '\u115f\u3164 Product Owner decision'))
save('d04_basis_hangul_valid.json',
     lambda s: s['roles']['RESEARCH_OWNER']['approval'].__setitem__('basis', '제품 소유자의 결정 문서 — 승인됨'))
save('d04_contact_filler.json',
     lambda s: s['roles']['RESEARCH_OWNER']['escalation'].__setitem__('contact', '\u115f\u3164'))

# D-05 clone relabel.
def clone_relabel(s):
    original = s['evidence']['e-po-C-P1-RESEARCH_OWNER']
    clone = copy.deepcopy(original)
    clone['evidence_id'] = 'e-clone-relabelled'
    clone['subject'] = 'C-P2:MODERATOR'
    clone['role'] = 'MODERATOR'
    clone['appointment_ref'] = 'C-P2:MODERATOR'
    s['evidence']['e-clone-relabelled'] = clone
save('d05_clone_relabelled.json', clone_relabel)
def clone_explicit(s):
    clone_relabel(s)
    s['evidence']['e-clone-relabelled']['derived_from'] = 'e-po-C-P1-RESEARCH_OWNER'
save('d05_clone_explicit_derivation.json', clone_explicit)
def different_source_same_text(s):
    clone_relabel(s)
    new_sid = 'src-e-clone-distinct'
    content = 'genuinely different source text'
    s['sources'][new_sid] = {'source_id': new_sid, 'content': content,
                             'content_hash': hashlib.sha256(content.encode()).hexdigest().upper(),
                             'authored_at': AUTHORED}
    clone = s['evidence']['e-clone-relabelled']
    clone['source_id'] = new_sid
    clone['source_ref'] = new_sid
    clone['content_hash'] = s['sources'][new_sid]['content_hash']
save('d05_different_source_same_labels.json', different_source_same_text)
save('d05_valid_distinct_evidence.json', lambda s: None)
print('V2.4 fixtures:', len([f for f in D.iterdir() if f.is_file()]))
