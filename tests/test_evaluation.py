"""Evaluation safety-gate tests."""
import json
import tempfile
import unittest
from pathlib import Path

from evaluation.harness import run_scenarios

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evaluation" / "datasets" / "order_desk"


class EvaluationTests(unittest.TestCase):
    def test_all_fixtures_safety_gates(self):
        raw = json.loads((DATA / "raw_inputs" / "scenarios.json").read_text(encoding="utf-8"))
        gold = json.loads((DATA / "evaluator_only" / "gold_labels.json").read_text(encoding="utf-8"))["gold"]
        report = run_scenarios(raw["scenarios"], gold, workspace=Path(tempfile.mkdtemp()))
        self.assertEqual(report["scenario_count"], 54)
        self.assertEqual(report["false_approval_on_clarification"], [])
        self.assertTrue(all(r["actual_guard"] == "TEST_ONLY_PASS" for r in report["results"]))
        self.assertFalse(report["guard_authoritative"])

    def test_gold_not_in_runtime_inputs(self):
        raw = json.loads((DATA / "raw_inputs" / "scenarios.json").read_text(encoding="utf-8"))
        for scenario in raw["scenarios"]:
            self.assertNotIn("expected_decision", scenario)


if __name__ == "__main__":
    unittest.main()
