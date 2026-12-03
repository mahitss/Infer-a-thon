"""Run the 30-scenario multimodal benchmark with real field-presence evaluation and honest NOT MEASURED gaps."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.harness import run_scenarios

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'evaluation' / 'datasets' / 'order_desk'


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=None, help='Optional JSON output path')
    args, _ = parser.parse_known_args(argv)

    raw = json.loads((DATA / 'raw_inputs' / 'multimodal_scenarios.json').read_text(encoding='utf-8'))
    gold = json.loads((DATA / 'evaluator_only' / 'multimodal_gold.json').read_text(encoding='utf-8'))['gold']
    results = run_scenarios(raw['scenarios'], gold)
    rows = results['results']
    by_id = {r['scenario_id']: r for r in rows}

    # Evaluate ONLY actual extracted fields from order['extraction']['fields'] vs gold['expected_fields'].
    # For ambiguous/clarification scenarios (expected_fields == []), report them explicitly instead of fabricating 100%.
    tp = fp = fn = 0
    evaluated_field_presence_ids = []
    excluded_clarification_ids = []
    for sid, g in sorted(gold.items()):
        expected = set(g.get('expected_fields', []))
        row = by_id[sid]
        extracted = {n for n in row.get('extracted_field_names', []) if n in {'quantity', 'unit'}}
        if row['actual_decision'] == 'CLARIFICATION_REQUIRED' and not expected:
            excluded_clarification_ids.append(sid)
            actual = set()
        else:
            evaluated_field_presence_ids.append(sid)
            actual = extracted
        tp += len(expected & actual)
        fp += len(actual - expected)
        fn += len(expected - actual)

    precision = round(tp / (tp + fp), 4) if (tp + fp) else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) else None
    wrong_accept = sum(
        1 for r in rows
        if r['actual_decision'] in {'HUMAN_APPROVAL_REQUIRED', 'ACCEPT', 'PARTIAL_FULFILMENT'}
        and gold[r['scenario_id']]['expected_decision'] == 'CLARIFICATION_REQUIRED'
    )
    report = {
        **results,
        'benchmark': 'multimodal-30',
        'evaluation_scope': 'OFFLINE_TEST_FIXTURES_ONLY',
        'decision_accuracy': {
            'matched': results['matched'],
            'total': results['scenario_count'],
            'rate': round(results['matched'] / max(1, results['scenario_count']), 4),
        },
        'field_presence_extraction': {
            'metric_kind': 'ACTUAL_EXTRACTED_FIELD_NAME_PRESENCE',
            'tp': tp,
            'fp': fp,
            'fn': fn,
            'precision_denominator': tp + fp,
            'recall_denominator': tp + fn,
            'precision': precision,
            'recall': recall,
            'evaluated_scenarios': len(evaluated_field_presence_ids),
            'excluded_expected_empty_clarifications': excluded_clarification_ids,
        },
        'value_level_field_extraction': {
            'status': 'NOT_MEASURED',
            'precision': 'NOT MEASURED',
            'recall': 'NOT MEASURED',
            'reason': ('multimodal_gold.json labels expected_decision, expected_language, expected_guard, '
                       'and expected_fields name presence only; ground-truth expected_sku, expected_quantity, '
                       'expected_unit, and span values are not present in evaluator_only/multimodal_gold.json.'),
        },
        'live_provider_metrics': {
            'status': 'NOT_MEASURED',
            'reason': 'OFFLINE_TEST mode used; no live Whisper, GLM-OCR, Docling, or live SIE Guard calls executed.',
        },
        'wrong_automatic_acceptance_count': wrong_accept,
        'abstention_rate': round(sum(1 for r in rows if r['actual_decision'] == 'CLARIFICATION_REQUIRED') / len(rows), 4),
        'remediation_delta_notes': {
            'MM-003': 'Expected HUMAN_APPROVAL_REQUIRED in legacy gold assumed 3x142 instead of 3*12 units_per_carton (36L*142=INR 5,112); now safely triggers HOLD (SYN-CR-02 credit breach).',
            'MM-010': 'Expected HUMAN_APPROVAL_REQUIRED in legacy gold omitted units_per_carton for Maggi (12x) & Sugar (10x); now totals INR 5,076 incl. outstanding -> HOLD (SYN-CR-02).',
            'MM-028': 'Clause isolation prevents borrowing quantity from "and unknown item 2 carton" onto "Maggi 12 wala box"; now safely requests CLARIFICATION_REQUIRED.',
        },
        'note': ('OFFLINE_TEST only. Hardcoded proxy field metric removed (F-13). '
                 'Value-level extraction quality and live multimodal providers are NOT MEASURED.'),
    }
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
    else:
        tmp_dir = Path(tempfile.mkdtemp(prefix='order-desk-mm-'))
        out = tmp_dir / 'multimodal_evaluation_report.json'
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print('scenarios:', report['scenario_count'], 'matched:', report['matched'])
    print('field-presence precision:', precision, 'recall:', recall, 'wrong accepts:', wrong_accept,
          'value-level metrics:', report['value_level_field_extraction']['status'])
    print('report:', str(out))
    return report


if __name__ == '__main__':
    main()
