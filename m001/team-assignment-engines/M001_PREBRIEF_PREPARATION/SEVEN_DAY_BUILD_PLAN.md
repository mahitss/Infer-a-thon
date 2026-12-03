# Seven-Day Build Plan — 5–11 December 2026 (Conditional)

**Mission:** M001 pre-brief preparation  
**Rule:** prioritize a genuinely working product over a large unfinished architecture. All scope depends on the 5 December brief.

## Day 0 — 5 December: brief intake

Run `DECEMBER_5_BRIEF_INTAKE_CHECKLIST.md`; resolve track, mandatory capabilities, SIE requirement, rubric, deliverables, data and restrictions. Product Owner decides Continue / Adapt / Switch via `PRODUCT_OWNER_DECISION_MATRIX.md`. Freeze a one-page MVP contract.

## Day 1 — 5 December: skeleton and fixtures

- Minimal data model and CLI/UI shell for one deal
- Synthetic evidence packet(s): WhatsApp-style text export, quote, PO, invoice, delivery note
- Immutable original storage + SHA-256 + source spans
- Golden fixture with known term states; no real participant data

## Day 2 — 6 December: extraction + reducer

- Deterministic extraction adapters for a bounded term set (quantity, unit price, payment terms, delivery)
- Evidence-first state reducer with explicit event labels and status machine
- Rule: silence/generic acknowledgement never acceptance
- Unit tests on golden fixtures

## Day 3 — 7 December: reconciliation + provenance

- Reconstructed terms vs PO/invoice/delivery → MATCH/CONFLICT/MISSING/AMBIGUOUS
- Field-level provenance report (source span per claim)
- Human-review record with reason and append-only audit
- End-to-end text-first demo passes on synthetic packet

## Day 4 — 8 December: agentic layer (bounded, if brief rewards it)

- Bounded read-only investigation loop with allowlisted tools
- Step/time/output budgets; persisted traces; deterministic verifier rejects unsound proposals
- Human approval before any consequential output; no sending/filing/payment
- If the brief does not reward agents, spend this day on evaluation and demo polish instead

## Day 5 — 9 December: evaluation and adversarial cases

- Labelled synthetic corpus with hard negatives: "okay"/"seen", conflicting messages, superseded quotes, missing PO
- Compare deterministic pipeline vs plain LLM baseline (if a model is authorized)
- Measure false-acceptance and false-conflict; add one SIE ablation only if SIE is usable
- Fix the highest-impact failures; freeze scope after this day

## Day 6 — 10 December: demonstration hardening

- One repeatable 3-minute demo: upload packet → reconstructed timeline → term states → reconciliation → human correction → exported provenance report
- Failure cases visible, not hidden; no mock presented as real inference
- README with exact reproduction commands and synthetic-data labels

## Day 7 — 11 December: submission readiness + buffer

- Package code, fixtures, evaluation results, architecture note, demo video/script
- Check submission format, deadlines, team registration names, team lead
- Final scope cut: remove anything unrehearsed; keep the working workflow intact

## Critical dependencies

Brief release (5 Dec); Product Owner track decision; team registration; authorized compute/model path; SIE availability if required; synthetic data; evaluation labels.

## Scope-cut order

1. Cut multilingual/voice/OCR before cutting deterministic core or provenance.
2. Cut SIE adapter before cutting the working text-first pipeline (unless SIE is mandatory).
3. Cut agent loop before cutting human approval or audit.
4. Never cut provenance, deterministic term-state rules, or the working demo.

## Evaluation strategy

Minimum demonstrable workflow: one B2B deal, one evidence packet, bounded term set, reconstruction + reconciliation + human correction + provenance export. Success = repeatable demo with measured behaviour and honest labels, not feature count.
