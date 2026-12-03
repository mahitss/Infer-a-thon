"""Replay the five mandatory demo cases offline."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.harness import run_scenarios

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "evaluation" / "datasets" / "order_desk"


def main() -> dict:
    raw = json.loads((DATA / "raw_inputs" / "demo_cases.json").read_text(encoding="utf-8"))
    gold = json.loads((DATA / "evaluator_only" / "gold_labels.json").read_text(encoding="utf-8"))["gold"]
    report = run_scenarios(raw["scenarios"], gold)
    out = ROOT / "evaluation" / "results" / "demo_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in report["results"]:
        print(r["scenario_id"], r["format"], r["language"], r["expected_decision"],
              "->", r["actual_decision"], "PASS" if r["passed"] else "FAIL")
    return report


if __name__ == "__main__":
    main()
