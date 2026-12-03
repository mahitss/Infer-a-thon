# -*- coding: utf-8 -*-
"""V2.5 NEW-D05-01 fixtures. All data is SYNTHETIC_TEST_DATA."""
import copy, hashlib
from pathlib import Path
D = Path(__file__).resolve().parent/'tests'/'fixtures'
BASE = json_load = __import__('json').loads((D/'valid_four_person.json').read_text(encoding='utf-8'))


def save(name, mutate):
    s = copy.deepcopy(BASE)
    mutate(s)
    (D/name).write_text(__import__('json').dumps(s, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def register_source(s, sid, content, authored='2026-11-26T23:00:00+00:00'):
    s['sources'][sid] = {'source_id': sid, 'content': content,
                         'content_hash': hashlib.sha256(content.encode()).hexdigest().upper(),
                         'authored_at': authored}


def clone_source(s, new_sid, from_eid='e-po-C-P1-RESEARCH_OWNER', authored=None):
    original = s['evidence'][from_eid]
    content = s['sources'][original['source_id']]['content']
    register_source(s, new_sid, content, authored or s['sources'][original['source_id']]['authored_at'])
    clone = copy.deepcopy(original)
    clone['evidence_id'] = 'e-' + new_sid
    clone['source_id'] = new_sid
    clone['source_ref'] = new_sid
    clone['content_hash'] = s['sources'][new_sid]['content_hash']
    s['evidence'][clone['evidence_id']] = clone
    return clone


# 1 same bytes, new source id, same candidate
save('v25_same_bytes_new_source_same_candidate.json', lambda s: clone_source(s, 'src-v25-1'))
# 2 same bytes, new source id, different candidate (canonical reproduction)
def different_candidate(s):
    c = clone_source(s, 'src-v25-2')
    c['subject'] = 'C-P2:MODERATOR'; c['role'] = 'MODERATOR'; c['appointment_ref'] = 'C-P2:MODERATOR'
save('v25_same_bytes_new_source_other_candidate.json', different_candidate)
# 3 changed subject
def changed_subject(s):
    c = clone_source(s, 'src-v25-3'); c['subject'] = 'C-P1:MODERATOR'
save('v25_same_bytes_changed_subject.json', changed_subject)
# 4 changed appointment
def changed_appointment(s):
    c = clone_source(s, 'src-v25-4'); c['appointment_ref'] = 'C-P1:ANALYST'
save('v25_same_bytes_changed_appointment.json', changed_appointment)
# 5 changed role
def changed_role(s):
    c = clone_source(s, 'src-v25-5'); c['role'] = 'ANALYST'
save('v25_same_bytes_changed_role.json', changed_role)
# 6 modified acquisition/authored metadata
def modified_acquisition(s):
    clone_source(s, 'src-v25-6', authored='2020-01-01T00:00:00+00:00')
save('v25_same_bytes_modified_acquisition.json', modified_acquisition)
# 7 modified recording metadata
def modified_recording(s):
    c = clone_source(s, 'src-v25-7'); c['recorded_at'] = '2020-01-01T00:00:00+00:00'
save('v25_same_bytes_modified_recording.json', modified_recording)
# 8 identical content with different provenance
def different_provenance(s):
    clone_source(s, 'src-v25-8', authored='2026-11-25T00:00:00+00:00')
save('v25_same_bytes_different_provenance.json', different_provenance)
# 9 legitimate shared-source reference via explicit derived_from
def legitimate(s):
    original = s['evidence']['e-po-C-P1-RESEARCH_OWNER']
    c = copy.deepcopy(original)
    c['evidence_id'] = 'e-v25-derived'
    c['subject'] = 'C-P1:CONTINUE_STOP_OWNER'
    c['role'] = 'CONTINUE_STOP_OWNER'
    c['appointment_ref'] = 'C-P1:CONTINUE_STOP_OWNER'
    c['derived_from'] = 'e-po-C-P1-RESEARCH_OWNER'
    s['evidence'][c['evidence_id']] = c
save('v25_legitimate_derived_association.json', legitimate)
# 10 unapproved shared-source reference (same source id, relabel, no derived_from)
def unapproved(s):
    original = s['evidence']['e-po-C-P1-RESEARCH_OWNER']
    c = copy.deepcopy(original)
    c['evidence_id'] = 'e-v25-unapproved'
    c['subject'] = 'C-P2:MODERATOR'; c['role'] = 'MODERATOR'; c['appointment_ref'] = 'C-P2:MODERATOR'
    s['evidence'][c['evidence_id']] = c
save('v25_unapproved_shared_source.json', unapproved)
# 11 stale digest
save('v25_stale_digest.json', lambda s: s['sources']['src-e-po-C-P1-RESEARCH_OWNER'].__setitem__('content_hash','0'*64))
# 12 incorrect declared digest on evidence
save('v25_incorrect_evidence_digest.json', lambda s: s['evidence']['e-po-C-P1-RESEARCH_OWNER'].__setitem__('content_hash','1'*64))
# 13 modified source bytes
def modified_bytes(s):
    sid = 'src-e-po-C-P1-RESEARCH_OWNER'
    s['sources'][sid]['content'] = sid + ' MODIFIED content'
save('v25_modified_source_bytes.json', modified_bytes)
# 14 concurrency not supported -> not-applicable fixture absent (documented in report)
# 15 evidence clone with new evidence id (same source id, no derived_from)
save('v25_evidence_clone_new_id.json', unapproved)
# 16 derived evidence with unverified parent
def unverified_parent(s):
    legitimate(s)
    s['evidence']['e-po-C-P1-RESEARCH_OWNER']['verification_status'] = 'PENDING'
save('v25_derived_unverified_parent.json', unverified_parent)
# 17 missing canonical source
save('v25_missing_canonical_source.json',
     lambda s: s['evidence']['e-po-C-P1-RESEARCH_OWNER'].__setitem__('source_id','src-MISSING'))
# 18 cyclic derived lineage
def cyclic(s):
    legitimate(s)
    s['evidence']['e-po-C-P1-RESEARCH_OWNER']['derived_from'] = 'e-v25-derived'
save('v25_cyclic_lineage.json', cyclic)
print('V2.5 fixtures written')
