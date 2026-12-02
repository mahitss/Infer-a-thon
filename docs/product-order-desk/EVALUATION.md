# Evaluation (M002.2 mode separation)

- 54 synthetic scenarios: `evaluation/datasets/order_desk/raw_inputs/scenarios.json`.
- Gold labels are evaluator-only: `evaluation/datasets/order_desk/evaluator_only/gold_labels.json`.
- Five demo cases: `.../raw_inputs/demo_cases.json`.

The runner explicitly selects `ExecutionMode.OFFLINE_TEST`. Its outputs declare:

- `execution_mode: OFFLINE_TEST`
- `guard_authoritative: false`
- Guard decision `TEST_ONLY_PASS` for all simulated cases

These are **not** SIE Guard model results and must never be reported as model accuracy. They evaluate deterministic business rules, abstention, approval boundaries, parser behaviour and prompt/template plumbing. Actual Guard inference evidence remains in the separate PREBUILD-011/PREBUILD-013 packages.

Commands:
```
python evaluation/run_evaluation.py
python evaluation/demo/run_demo.py
python -m unittest discover -s tests -v
python -m unittest tests.test_guard_security -v
```
