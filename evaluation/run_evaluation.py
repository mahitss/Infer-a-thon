"""Run the 54-scenario offline evaluation and write a JSON report into an isolated temp path unless --output is set."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.harness import run_scenarios

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evaluation" / "datasets" / "order_desk"


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=None, help="Optional JSON output path")
    args, _ = parser.parse_known_args(argv)

    raw = json.loads((DATA / "raw_inputs" / "scenarios.json").read_text(encoding="utf-8"))
    gold = json.loads((DATA / "evaluator_only" / "gold_labels.json").read_text(encoding="utf-8"))["gold"]
    report = run_scenarios(raw["scenarios"], gold)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
    else:
        tmp_dir = Path(tempfile.mkdtemp(prefix="order-desk-eval-"))
        out = tmp_dir / "evaluation_report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("scenarios:", report["scenario_count"], "matched:", report["matched"])
    print("false approvals on clarification:", len(report["false_approval_on_clarification"]))
    print("report:", str(out))
    return report


if __name__ == "__main__":
    main()
