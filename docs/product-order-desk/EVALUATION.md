# Evaluation

- 54 synthetic scenarios: `evaluation/datasets/order_desk/raw_inputs/scenarios.json`.
- Gold labels are evaluator-only: `evaluation/datasets/order_desk/evaluator_only/gold_labels.json`.
- Five mandatory demo cases: `.../raw_inputs/demo_cases.json`.
- Runner: `python evaluation/run_evaluation.py`; demo: `python evaluation/demo/run_demo.py`.
- Tests: `python -m unittest discover -s tests -v`.

Metrics are counts and safety gates, not model-quality claims. Offline SIE stubs are
labelled `OFFLINE_STUB` and never presented as real inference. Live Guard evidence
is in the PREBUILD-013 package, not in this repository.
