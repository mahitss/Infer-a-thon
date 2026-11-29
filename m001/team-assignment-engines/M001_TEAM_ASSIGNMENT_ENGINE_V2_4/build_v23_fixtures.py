# -*- coding: utf-8 -*-
"""V2.3 focused fixtures for D-01, D-02 and D-03. All data is SYNTHETIC_TEST_DATA."""
import copy, json
from pathlib import Path
D = Path(__file__).resolve().parent / 'tests' / 'fixtures'
BASE = json.loads((D / 'valid_four_person.json').read_text(encoding='utf-8'))


def save(name, mutate):
    s = copy.deepcopy(BASE)
    mutate(s)
    (D / name).write_text(json.dumps(s, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def set_basis(v):
    return lambda s: s['roles']['RESEARCH_OWNER']['approval'].__setitem__('basis', v)


def set_rationale(v):
    return lambda s: s['combination_approvals'][0].__setitem__('rationale', v)


# D-01 identity binding.
save('d01_appointment_other_candidate.json',
     lambda s: s['appointments'].__setitem__(0, {'candidate_ref': 'C-P2', 'role': 'RESEARCH_OWNER',
                                                 'state': 'FORMALLY_APPOINTED'}))
def acceptance_other(s):
    s['roles']['MODERATOR']['candidate_ref'] = 'C-P1'
    s['appointments'] = [a for a in s['appointments'] if a['role'] != 'MODERATOR']
    s['appointments'].append({'candidate_ref': 'C-P2', 'role': 'MODERATOR', 'state': 'FORMALLY_APPOINTED'})
    s['roles']['MODERATOR']['acceptance']['evidence_id'] = 'e-acc-C-P1-RESEARCH_OWNER'
save('d01_acceptance_other_candidate.json', acceptance_other)
save('d01_formal_evidence_other_appointment.json',
     lambda s: s['evidence']['e-form-C-P1-RESEARCH_OWNER'].__setitem__('appointment_ref', 'C-P4:ANALYST'))
save('d01_po_evidence_other_appointment.json',
     lambda s: s['evidence']['e-po-C-P1-RESEARCH_OWNER'].__setitem__('appointment_ref', 'C-P4:ANALYST'))
save('d01_stale_candidate.json',
     lambda s: s['candidates']['C-P1'].__setitem__('active', False))
save('d01_duplicate_candidate.json',
     lambda s: s['candidates'].__setitem__('C-P1-copy', {'candidate_ref': 'C-P1', 'active': True,
                                                        'fixture_marker': 'SYNTHETIC_TEST_DATA'}))
def conflicting(s):
    s['roles']['RESEARCH_OWNER']['candidate_ref'] = 'C-P4'
    s['roles']['RESEARCH_OWNER']['acceptance']['evidence_id'] = 'e-acc-C-P1-RESEARCH_OWNER'
save('d01_conflicting_identity.json', conflicting)
save('d01_valid_multirole.json', lambda s: None)

# D-02 Unicode content.
UNICODE_VALUES = {
    'mark_only': '\u0301\u0301\u0301',                       # Mn only
    'spacing_mark_only': '\u093e\u093e',                     # Mc only
    'enclosing_mark_only': '\u20dd\u20dd',                   # Me only
    'variation_selector_only': '\ufe0f\ufe0f',               # Mn VS16 only
    'format_and_mark': '\u200b\u0301\u200e',                 # Cf + Mn
    'whitespace_and_invisible': ' \t\u200b\u2060\n ',
    'private_use_only': '\ue000\ue001',
    'unassigned_only': '\u0378\u0378',
    'accented_nfc': 'Décision du Product Owner — approbation documentée',
    'accented_nfd': 'De\u0301cision du Product Owner — approbation documente\u0301e',
    'indic_conjunct': 'उत्पाद स्वामी का दस्तावेज़ अनुमोदन — क्षेत्र परीक्षण',
    'arabic_rtl': 'موافقة مالك المنتج موثقة — اختبار عربي',
    'arabic_rtl_marks': '\u200eموافقة مالك المنتج\u200f موثقة',
    'emoji_zwj': 'PO approval 👩‍💻 documented with family 👨‍👩‍👧‍👦',
    'meaningful_punctuation': 'Approved: yes — decision recorded (2026-11-27).',
}
for tag, value in UNICODE_VALUES.items():
    save('d02_basis_' + tag + '.json', set_basis(value))
    if tag in ('mark_only', 'format_and_mark', 'emoji_zwj', 'indic_conjunct', 'arabic_rtl_marks'):
        save('d02_rationale_' + tag + '.json', set_rationale(value))
def ref_collision(s):
    s['candidates']['C-P1-nfd'] = {'candidate_ref': 'C-P1-nfd', 'active': True,
                                   'fixture_marker': 'SYNTHETIC_TEST_DATA'}
    s['candidates']['C-P1-nfd']['candidate_ref'] = 'C-P1-e\u0301'
save('d02_unicode_reference_collision.json', ref_collision)

# D-03 evidence signature.
def clone_evidence(s, source_id, new_id, role=None, source_ref=None):
    rec = copy.deepcopy(s['evidence'][source_id])
    rec['evidence_id'] = new_id
    if role is not None:
        rec['role'] = role
    if source_ref is not None:
        rec['source_ref'] = source_ref
    s['evidence'][new_id] = rec
    return rec

save('d03_duplicate_changed_role.json',
     lambda s: clone_evidence(s, 'e-po-C-P1-RESEARCH_OWNER', 'e-po-clone', 'CONTINUE_STOP_OWNER'))
save('d03_unknown_role.json',
     lambda s: s['evidence']['e-po-C-P1-RESEARCH_OWNER'].__setitem__('role', 'NOT_A_ROLE'))
save('d03_missing_role.json',
     lambda s: s['evidence']['e-po-C-P1-RESEARCH_OWNER'].__setitem__('role', None))
def padded_role(s):
    rec = s['evidence']['e-po-C-P1-RESEARCH_OWNER']
    rec['role'] = ' RESEARCH_OWNER '
    rec['appointment_ref'] = 'C-P1: RESEARCH_OWNER '
save('d03_padded_role.json', padded_role)
def case_role(s):
    rec = s['evidence']['e-po-C-P1-RESEARCH_OWNER']
    rec['role'] = 'research_owner'
    rec['appointment_ref'] = 'C-P1:research_owner'
save('d03_case_variant_role.json', case_role)
save('d03_contradictory_role.json',
     lambda s: s['evidence']['e-po-C-P1-RESEARCH_OWNER'].__setitem__('appointment_ref', 'C-P1:ANALYST'))
def different_provenance(s):
    clone_evidence(s, 'e-po-C-P1-RESEARCH_OWNER', 'e-po-distinct', 'RESEARCH_OWNER')
    sid = 'src-e-po-distinct'
    content = sid + ' content'
    s['sources'][sid] = {'source_id': sid, 'content': content,
                         'content_hash': __import__('hashlib').sha256(content.encode()).hexdigest().upper(),
                         'authored_at': '2026-11-26T23:00:00+00:00'}
    rec = s['evidence']['e-po-distinct']
    rec['source_id'] = sid
    rec['source_ref'] = sid
    rec['content_hash'] = s['sources'][sid]['content_hash']
save('d03_different_provenance.json', different_provenance)
save('d03_valid_acceptance.json', lambda s: None)
save('d03_valid_non_acceptance.json', lambda s: None)
print('V2.3 fixtures written:', len([f for f in D.iterdir() if f.is_file()]))
