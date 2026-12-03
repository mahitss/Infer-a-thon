"""Replay the five mandatory demo cases offline inside an isolated temporary path unless --output is set."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.harness import run_scenarios

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "evaluation" / "datasets" / "order_desk"


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=None, help="Optional JSON output path")
    args, _ = parser.parse_known_args(argv)

    raw = json.loads((DATA / "raw_inputs" / "demo_cases.json").read_text(encoding="utf-8"))
    gold = json.loads((DATA / "evaluator_only" / "gold_labels.json").read_text(encoding="utf-8"))["gold"]
    report = run_scenarios(raw["scenarios"], gold)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
    else:
        tmp_dir = Path(tempfile.mkdtemp(prefix="order-desk-demo-"))
        out = tmp_dir / "demo_report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in report["results"]:
        print(r["scenario_id"], r["format"], r["language"], r["expected_decision"],
              "->", r["actual_decision"], "PASS" if r["passed"] else "FAIL")
    return report


if __name__ == "__main__":
    main()
