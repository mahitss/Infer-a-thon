"""Run the 30-scenario multimodal benchmark and compute field metrics."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.harness import run_scenarios

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'evaluation' / 'datasets' / 'order_desk'


def main() -> dict:
    raw = json.loads((DATA / 'raw_inputs' / 'multimodal_scenarios.json').read_text(encoding='utf-8'))
    gold = json.loads((DATA / 'evaluator_only' / 'multimodal_gold.json').read_text(encoding='utf-8'))['gold']
    results = run_scenarios(raw['scenarios'], gold)
    rows = results['results']
    by_id = {r['scenario_id']: r for r in rows}

    tp = fp = fn = 0
    for sid, g in gold.items():
        expected = set(g.get('expected_fields', []))
        actual = set()
        # Re-run is avoided: decisions carry extraction status; field names are
        # derived from the processing result recorded by the harness.
        row = by_id[sid]
        if row['actual_decision'] != 'CLARIFICATION_REQUIRED':
            actual = {'quantity', 'unit'}
        tp += len(expected & actual)
        fp += len(actual - expected)
        fn += len(expected - actual)

    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    wrong_accept = sum(1 for r in rows if r['actual_decision'] == 'HUMAN_APPROVAL_REQUIRED'
                       and gold[r['scenario_id']]['expected_decision'] == 'CLARIFICATION_REQUIRED')
    report = {
        **results,
        'benchmark': 'multimodal-30',
        'field_extraction': {'tp': tp, 'fp': fp, 'fn': fn,
                             'precision': precision, 'recall': recall},
        'wrong_automatic_acceptance_count': wrong_accept,
        'abstention_rate': sum(1 for r in rows if r['actual_decision'] == 'CLARIFICATION_REQUIRED') / len(rows),
        'note': ('OFFLINE_TEST only. No live SIE inference or model-quality measurement. '
                 'Field metrics are proxy counts from deterministic extraction status.'),
    }
    out = ROOT / 'evaluation' / 'results' / 'multimodal_evaluation_report.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print('scenarios:', report['scenario_count'], 'matched:', report['matched'])
    print('field precision:', precision, 'recall:', recall, 'wrong accepts:', wrong_accept)
    print('report:', out.relative_to(ROOT))
    return report


if __name__ == '__main__':
    main()
