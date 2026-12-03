"""Run the 54-scenario offline evaluation and write a JSON report."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.harness import run_scenarios

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evaluation" / "datasets" / "order_desk"


def main() -> dict:
    raw = json.loads((DATA / "raw_inputs" / "scenarios.json").read_text(encoding="utf-8"))
    gold = json.loads((DATA / "evaluator_only" / "gold_labels.json").read_text(encoding="utf-8"))["gold"]
    report = run_scenarios(raw["scenarios"], gold)
    out = ROOT / "evaluation" / "results" / "evaluation_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("scenarios:", report["scenario_count"], "matched:", report["matched"])
    print("false approvals on clarification:", len(report["false_approval_on_clarification"]))
    print("report:", out.relative_to(ROOT))
    return report


if __name__ == "__main__":
    main()
