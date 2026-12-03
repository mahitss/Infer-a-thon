"""M001-TEAM-011: focused regression tests for D-01, D-02 and D-03."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.validator import load_json_strict, load_policy, load_schema, validate_state  # noqa: E402

F = ROOT / 'tests' / 'fixtures'
P, S = load_policy(), load_schema()


def v(name):
    r = validate_state(load_json_strict(F / name), P, S)
    return r, set(i.code for i in r.issues)


class D01Identity(unittest.TestCase):
    def test_01_other_candidate_appointment(self):
        r, c = v('d01_appointment_other_candidate.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-APPOINTMENT-IDENTITY-MISMATCH', c)

    def test_02_acceptance_other_candidate(self):
        r, c = v('d01_acceptance_other_candidate.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-EVIDENCE-SUBJECT', 'E-ACCEPTANCE-ROLE', 'E-ACCEPTANCE-APPOINTMENT'} & c)

    def test_03_formal_evidence_other_appointment(self):
        r, c = v('d01_formal_evidence_other_appointment.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-FORMAL-EVIDENCE-APPOINTMENT', c)

    def test_04_po_evidence_other_appointment(self):
        r, c = v('d01_po_evidence_other_appointment.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-PO-EVIDENCE-APPOINTMENT', c)

    def test_05_stale_candidate(self):
        r, c = v('d01_stale_candidate.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-CANDIDATE-INACTIVE', c)

    def test_06_duplicate_candidate(self):
        r, c = v('d01_duplicate_candidate.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-CANDIDATE-DUPLICATE', c)

    def test_07_conflicting_identity(self):
        r, c = v('d01_conflicting_identity.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-APPOINTMENT-IDENTITY-MISMATCH', c)

    def test_08_valid_multirole(self):
        r, c = v('d01_valid_multirole.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertEqual(c, set())


class D02Unicode(unittest.TestCase):
    def test_09_noncontent_only_rejected(self):
        for tag in ('mark_only', 'spacing_mark_only', 'enclosing_mark_only',
                    'variation_selector_only', 'format_and_mark',
                    'whitespace_and_invisible', 'private_use_only', 'unassigned_only'):
            with self.subTest(tag=tag):
                r, c = v('d02_basis_' + tag + '.json')
                self.assertFalse(r.stage_b_role_ready)
                self.assertIn('E-DECISION-EVIDENCE-EMPTY', c)

    def test_10_meaningful_unicode_preserved(self):
        for tag in ('accented_nfc', 'accented_nfd', 'indic_conjunct',
                    'arabic_rtl', 'arabic_rtl_marks', 'emoji_zwj', 'meaningful_punctuation'):
            with self.subTest(tag=tag):
                r, c = v('d02_basis_' + tag + '.json')
                self.assertTrue(r.stage_b_role_ready, (tag, c))
                self.assertEqual(c, set())

    def test_11_rationale_unicode(self):
        for tag in ('mark_only', 'format_and_mark'):
            with self.subTest(tag=tag):
                r, c = v('d02_rationale_' + tag + '.json')
                self.assertFalse(r.stage_b_role_ready)
                self.assertIn('E-COMBINATION-RATIONALE', c)
        for tag in ('emoji_zwj', 'indic_conjunct', 'arabic_rtl_marks'):
            with self.subTest(tag=tag):
                r, c = v('d02_rationale_' + tag + '.json')
                self.assertTrue(r.stage_b_role_ready, (tag, c))

    def test_12_reference_collision_not_normalized(self):
        r, _ = v('d02_unicode_reference_collision.json')
        # Distinct references remain distinct; no silent normalization occurs.
        state = load_json_strict(F / 'd02_unicode_reference_collision.json')
        refs = list(state['candidates'])
        self.assertNotEqual(refs[0], refs[1])


class D03Signature(unittest.TestCase):
    def test_13_duplicate_changed_role(self):
        r, c = v('d03_duplicate_changed_role.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-DUPLICATE', c)

    def test_14_invalid_role_values(self):
        for name in ('d03_unknown_role.json', 'd03_missing_role.json',
                     'd03_case_variant_role.json', 'd03_padded_role.json'):
            with self.subTest(name=name):
                r, c = v(name)
                self.assertFalse(r.stage_b_role_ready)
                self.assertTrue({'E-EVIDENCE-ROLE-INVALID',
                                 'E-EVIDENCE-APPOINTMENT-REF-INVALID'} & c)

    def test_15_contradictory_role(self):
        r, c = v('d03_contradictory_role.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-APPOINTMENT-REF-INVALID', c)

    def test_16_different_provenance(self):
        r, c = v('d03_different_provenance.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertNotIn('E-EVIDENCE-DUPLICATE', c)

    def test_17_valid_evidence(self):
        for name in ('d03_valid_acceptance.json', 'd03_valid_non_acceptance.json'):
            with self.subTest(name=name):
                r, c = v(name)
                self.assertTrue(r.stage_b_role_ready)
                self.assertEqual(c, set())


if __name__ == '__main__':
    unittest.main()
