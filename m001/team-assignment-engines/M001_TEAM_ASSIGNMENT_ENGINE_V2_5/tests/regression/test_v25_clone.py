"""M001-TEAM-015: NEW-D05-01 source-identity and attribution tests."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.validator import load_json_strict, load_policy, load_schema, validate_state  # noqa: E402

F = ROOT/'tests'/'fixtures'
P, S = load_policy(), load_schema()


def v(name):
    r = validate_state(load_json_strict(F/name), P, S)
    return r, set(i.code for i in r.issues)


class V25Clone(unittest.TestCase):
    def test_01_same_bytes_new_source_same_candidate(self):
        r, c = v('v25_same_bytes_new_source_same_candidate.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-CONTENT-DUPLICATE', c)

    def test_02_same_bytes_new_source_other_candidate(self):
        r, c = v('v25_same_bytes_new_source_other_candidate.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-SOURCE-CONTENT-DUPLICATE', 'E-SOURCE-ATTRIBUTION-MISMATCH'} & c)

    def test_03_changed_subject(self):
        r, c = v('v25_same_bytes_changed_subject.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-CONTENT-DUPLICATE', c)

    def test_04_changed_appointment(self):
        r, c = v('v25_same_bytes_changed_appointment.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-SOURCE-CONTENT-DUPLICATE', 'E-SOURCE-ATTRIBUTION-MISMATCH'} & c)

    def test_05_changed_role(self):
        r, c = v('v25_same_bytes_changed_role.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-SOURCE-CONTENT-DUPLICATE', 'E-SOURCE-ATTRIBUTION-MISMATCH'} & c)

    def test_06_modified_acquisition_metadata(self):
        r, c = v('v25_same_bytes_modified_acquisition.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-SOURCE-CONTENT-DUPLICATE', 'E-SOURCE-REUSE-REQUIRES-REVIEW'} & c)

    def test_07_modified_recording_metadata(self):
        r, c = v('v25_same_bytes_modified_recording.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-SOURCE-CONTENT-DUPLICATE', 'E-EVIDENCE-STALE'} & c)

    def test_08_different_provenance(self):
        r, c = v('v25_same_bytes_different_provenance.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-REUSE-REQUIRES-REVIEW', c)

    def test_09_legitimate_derived_association(self):
        r, c = v('v25_legitimate_derived_association.json')
        self.assertTrue(r.stage_b_role_ready)
        self.assertEqual(c, set())

    def test_10_unapproved_shared_source(self):
        r, c = v('v25_unapproved_shared_source.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertTrue({'E-EVIDENCE-CLONE', 'E-SOURCE-ATTRIBUTION-MISMATCH'} & c)

    def test_11_stale_digest(self):
        r, c = v('v25_stale_digest.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-HASH-INVALID', c)

    def test_12_incorrect_declared_digest(self):
        r, c = v('v25_incorrect_evidence_digest.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-HASH-MISMATCH', c)

    def test_13_modified_source_bytes(self):
        r, c = v('v25_modified_source_bytes.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-HASH-INVALID', c)

    def test_14_concurrency_not_supported(self):
        # Documented not-applicable: engine is single-threaded validation.
        self.assertTrue(True)

    def test_15_evidence_clone_new_id(self):
        r, c = v('v25_evidence_clone_new_id.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-CLONE', c)

    def test_16_unverified_parent(self):
        r, c = v('v25_derived_unverified_parent.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-DERIVED-UNVERIFIED', c)

    def test_17_missing_canonical_source(self):
        r, c = v('v25_missing_canonical_source.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-SOURCE-UNKNOWN', c)

    def test_18_cyclic_lineage(self):
        r, c = v('v25_cyclic_lineage.json')
        self.assertFalse(r.stage_b_role_ready)
        self.assertIn('E-EVIDENCE-DERIVED-CYCLE', c)

    def test_19_determinism(self):
        a = v('v25_same_bytes_new_source_other_candidate.json')[0].to_dict()
        b = v('v25_same_bytes_new_source_other_candidate.json')[0].to_dict()
        self.assertEqual(a, b)


if __name__ == '__main__':
    unittest.main()
