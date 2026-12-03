#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Render decision-boundary and Stage B reconciliation deliverables."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent
dec = json.loads((ROOT/'analysis'/'decision_boundary.json').read_text(encoding='utf-8'))
rec = json.loads((ROOT/'analysis'/'stage_b_reconciliation.json').read_text(encoding='utf-8'))


def s(v, n=500):
    return str(v).replace('|', '/').replace('\n', ' ')[:n]


lines = ['# M001 V2.4 — Product Owner Decisions for N-10, N-13, N-14', '',
         '**Mission:** M001-TEAM-014  ',
         '**Evidence:** `analysis/decision_boundary.json`, `reports/DECISION_AGENT_NOTES.md`', '',
         'All three decisions are **UNDECIDED**. No policy was invented, no numeric window selected,',
         'and no revocation rule chosen. Local usernames and personal paths are redacted.', '',
         '| ID | Severity | Owner approval required | Status |', '|---|---|---|---|']
for f in dec['findings']:
    lines.append('| %s | %s | %s | %s |' % (f['finding_id'], f['original_severity'],
                 f.get('requires_product_owner_or_human_approval'), f['decision_status']))
lines += ['', '## Decision details', '']
for f in dec['findings']:
    lines += ['### %s — %s' % (f['finding_id'], f['title']), '',
              '- Current detection guarantees: %s' % s(f.get('current_detection_guarantees'), 700),
              '- What remains ambiguous: %s' % s(f.get('what_remains_ambiguous'), 700),
              '- Scenarios that must remain blocked pending approval: %s' %
              s(f.get('scenarios_that_must_remain_blocked_pending_approval'), 700),
              '- Options and consequences: %s' % s(f.get('decision_options'), 1200)]
    for key in ('evidence_types_needing_freshness_limits', 'authoritative_clock_or_timestamp',
                'consequences_of_different_windows', 'prospective_vs_historical_revocation',
                'prior_decisions_visibility', 'effect_on_appointments_and_approvals',
                'audit_history_preservation_requirements'):
        if key in f:
            lines.append('- %s: %s' % (key.replace('_', ' '), s(f[key], 700)))
    lines.append('')
lines += ['## Dependent gates', '', s(dec.get('cross_finding_gates'), 1500), '',
          'No PASS from engineering tests resolves these decisions or authorizes research execution.', '']
(ROOT/'M001_N10_N13_N14_PRODUCT_OWNER_DECISIONS.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')

lines = ['# M001 V2.4 — Final Stage B Reconciliation', '',
         '**Mission:** M001-TEAM-014  ',
         '**Evidence:** `analysis/stage_b_reconciliation.json`', '',
         '## Reported progress verification', '',
         '- Claim: %s' % s(rec['reported_progress_check'].get('reported_claim')),
         '- Technically substantiated (%d): %s' % (rec['reported_progress_check'].get('technically_substantiated_count'),
                                                  ', '.join(rec['reported_progress_check'].get('technically_substantiated_rows', []))),
         '- Partial: %s' % ', '.join(rec['reported_progress_check'].get('partially_substantiated_rows', [])),
         '- Not substantiated: %s' % ', '.join(rec['reported_progress_check'].get('not_substantiated_rows', [])),
         '- Qualification: %s' % s(rec['reported_progress_check'].get('verification_result'), 700),
         '', '## Nine blocker rows', '',
         '| ID | Technical resolution | Classification | Status |', '|---|---|---|---|']
for row in rec['nine_blocker_reconciliation']:
    lines.append('| %s | %s | %s | %s |' % (row.get('finding_id'), s(row.get('technical_resolution'), 160),
                                          s(row.get('classification'), 160), s(row.get('status'), 80)))
lines += ['', '## Remaining blockers and dependencies', '',
          '| Blocker | Classification | Status | Basis |', '|---|---|---|---|']
for row in rec['remaining_stage_b_blockers']:
    lines.append('| %s | %s | %s | %s |' % (s(row.get('blocker'), 180), s(row.get('classification'), 100),
                                          row.get('decision_status'), s(row.get('basis'), 450)))
lines += ['', '## Conclusion', '', s(rec['stage_b_readiness_conclusion'].get('declaration'), 1400), '',
          'Stage B remains NOT READY. Technical PASS does not declare staffing completeness,',
          'recruitment authorization, field-validation authorization or operational safeguards.', '']
(ROOT/'M001_STAGE_B_FINAL_RECONCILIATION.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
print('rendered decision and reconciliation deliverables')
