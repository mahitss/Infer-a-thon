"""M001-TEAM-013: tests for EVID-03, EVID-06, ID-02, ID-07, D-04, D-05."""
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


class V24Residuals(unittest.TestCase):
    # EVID-03
    def test_01_stale_hash(self):
        r, c = v('ev03_stale_hash.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-HASH-MISMATCH', c)

    def test_02_copied_hash(self):
        r, c = v('ev03_copied_hash.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-HASH-MISMATCH', c)

    def test_03_source_content_changed(self):
        r, c = v('ev03_source_content_changed.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-SOURCE-HASH-INVALID', 'E-SOURCE-HASH-MISMATCH'} & c)

    def test_04_source_substitution(self):
        r, c = v('ev03_source_substitution.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-HASH-MISMATCH', c)

    def test_05_unknown_source(self):
        r, c = v('ev03_unknown_source.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-UNKNOWN', c)

    def test_06_valid_source(self):
        r, c = v('ev03_valid_source.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertEqual(c, set())

    # EVID-06
    def test_07_acquired_before_authored(self):
        r, c = v('ev06_acquired_before_authored.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-STALE', c)

    def test_08_recorded_before_acquired(self):
        r, c = v('ev06_recorded_before_acquired.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-STALE', c)

    def test_09_missing_timestamps(self):
        r, c = v('ev06_missing_timestamps.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-TIMESTAMP-MISSING', c)

    def test_10_naive_timestamp(self):
        r, c = v('ev06_naive_timestamp.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-TIMESTAMP-INVALID', 'E-EVIDENCE-TIMESTAMP-MISSING'} & c)

    def test_11_equivalent_offsets(self):
        r, c = v('ev06_equivalent_offsets.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertEqual(c, set())

    def test_12_timestamp_mismatch(self):
        r, c = v('ev06_timestamp_mismatch.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-TIMESTAMP-MISMATCH', c)

    def test_13_combination_before_acquisition(self):
        r, c = v('ev06_combination_before_acquisition.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-STALE', c)

    # ID-02
    def test_14_nfc_nfd_collision(self):
        r, c = v('id02_nfc_nfd_collision.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-CANDIDATE-IDENTITY-COLLISION', c)

    def test_15_case_and_compatibility_collisions(self):
        for name in ('id02_case_collision.json', 'id02_compatibility_collision.json',
                     'id02_zerowidth_variant.json'):
            with self.subTest(name=name):
                r, c = v(name)
                self.assertFalse(r.stage_b_role_ready)
                self.assertIn('E-CANDIDATE-IDENTITY-COLLISION', c)

    def test_16_valid_international_and_unresolved_confusable(self):
        r, c = v('id02_valid_international.json')
        self.assertTrue(r.stage_b_role_ready)
        r2, c2 = v('id02_confusable_lookalike.json')
        # Unicode confusable mapping is an unresolved policy decision; no silent merge.
        self.assertNotIn('E-CANDIDATE-IDENTITY-COLLISION', c2)

    # ID-07
    def test_17_valid_alias(self):
        r, c = v('id07_valid_alias.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertEqual(c, set())

    def test_18_conflicting_alias(self):
        r, c = v('id07_conflicting_alias.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-ALIAS-CONFLICT', 'E-ALIAS-UNVERIFIED'} & c)

    def test_19_unverified_alias(self):
        r, c = v('id07_unverified_alias.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-ALIAS-UNVERIFIED', c)

    def test_20_alias_split_requires_approval(self):
        r, c = v('id07_alias_split_requires_approval.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-COMBINATION-APPROVAL-MISSING', c)

    def test_21_unknown_alias(self):
        r, c = v('id07_unknown_alias.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-CANDIDATE-UNKNOWN', c)

    # D-04
    def test_22_glyphless_fillers(self):
        for tag in ('115f', '1160', '3164', 'ffa0'):
            with self.subTest(tag=tag):
                r, c = v('d04_basis_' + tag + '.json')
                self.assertFalse(r.stage_b_role_ready)
                self.assertIn('E-DECISION-EVIDENCE-EMPTY', c)

    def test_23_meaningful_hangul_and_mixed(self):
        for name in ('d04_basis_hangul_valid.json', 'd04_basis_mixed.json'):
            with self.subTest(name=name):
                r, c = v(name)
                self.assertTrue(r.stage_b_role_ready)
                self.assertEqual(c, set())

    def test_24_filler_contact(self):
        r, c = v('d04_contact_filler.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-ESCALATION-CONTACT', c)

    # D-05
    def test_25_clone_relabelled(self):
        r, c = v('d05_clone_relabelled.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-CLONE', c)

    def test_26_explicit_derivation(self):
        r, c = v('d05_clone_explicit_derivation.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertEqual(c, set())

    def test_27_different_source(self):
        r, c = v('d05_different_source_same_labels.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertNotIn('E-EVIDENCE-CLONE', c)


if __name__ == '__main__':
    unittest.main()
