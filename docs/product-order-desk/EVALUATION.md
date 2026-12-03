# Evaluation (M002.2 mode separation)

- 54 synthetic scenarios: `evaluation/datasets/order_desk/raw_inputs/scenarios.json`.
- Gold labels are evaluator-only: `evaluation/datasets/order_desk/evaluator_only/gold_labels.json`.
- Five demo cases: `.../raw_inputs/demo_cases.json`.

The runner explicitly selects `ExecutionMode.OFFLINE_TEST`. Its outputs declare:

- `execution_mode: OFFLINE_TEST`
- `guard_authoritative: false`
- Guard decision `TEST_ONLY_PASS` for all simulated cases

These are **not** SIE Guard or live OCR/ASR model results and must never be reported as model accuracy. They evaluate deterministic business rules, abstention, approval boundaries, parser behaviour and prompt/template plumbing. Actual Guard inference evidence remains in the separate PREBUILD-011/PREBUILD-013 packages.

## Multimodal evaluation & honest metric boundaries (M002.7.1)
`evaluation/run_multimodal_evaluation.py` removes legacy hardcoded proxy counts (`F-13`). It reports:
- **Decision accuracy & false approvals on clarification** over synthetic scenarios (note that after `F-12` fixes, `MM-003` and `MM-010` cleanly trigger `HOLD` on credit limit once `units_per_carton` conversion stops 10x/12x underbilling, and `MM-028` cleanly clarifies `"and unknown item"`).
- **Field-presence extraction metrics (`quantity` / `unit`)** derived strictly from `order["extraction"]["fields"]`, with explicit TP/FP/FN, denominators, and excluded clarification IDs.
- **Value-level extraction (`SKU`, numeric quantity, units, spans) & live providers:** explicitly reported as **`NOT_MEASURED`** because `multimodal_gold.json` lacks ground-truth SKU/numeric labels and `SIE_MODE=OFFLINE_TEST` uses simulated fixtures only.

Commands (default to isolated temporary workspaces so git working tree stays clean; pass `--output <path>` to save artifacts):
```
python -m unittest discover -s tests -v
python evaluation/run_evaluation.py
python evaluation/demo/run_demo.py
python evaluation/run_multimodal_evaluation.py
python evaluation/run_e2e_workflow.py
```

The end-to-end runner starts a local in-process server in an isolated temp workspace (overridable via `ORDER_DESK_E2E_DIR`), logs in, submits five cases across text/audio/image/PDF and English/Hindi/Hinglish, approves valid orders, executes mock transactions (verifying second execution triggers HTTP `409 ORDER_ALREADY_COMPLETED` with unchanged `txn_id` and `CONSUMED` Guard receipt), and records non-authoritative run results cleanly.
