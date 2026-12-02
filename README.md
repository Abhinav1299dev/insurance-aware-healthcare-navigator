# Insurance-Aware Healthcare Navigator (P51)

Capstone project, Group P51, Dr. Vishwanath Karad MIT World Peace University, Pune (2026-27).
Guide: Dr. Reshma Sonar. Team: Abhinav Yadav, Naresh Panjiyar.

The system reads a person's health insurance policy, understands the care they need, and recommends hospitals
with an estimated out-of-pocket cost and an explanation that cites the policy clauses behind it.

## Status (Phase I prototype)

| Part | Status |
|---|---|
| Decision core: eligibility rules, out-of-pocket estimator, ranking with factor contributions (M3, M5) | Implemented, 12 unit tests passing |
| Web interface prototype | Implemented on a sample scenario |
| Policy OCR and coverage extraction (M2) | Next |
| Hybrid clause retrieval (M4) and LLM explanations (M5) | Next |
| FastAPI backend, PostgreSQL, LightGBM ranker (M6, M5) | Next |

All hospitals, the insurer and the policy wording in the sample scenario are fictional.

## Layout

```
core/decision.py     eligibility rules, cost estimate, ranking
core/scenario.py     runs the core on the sample scenario, writes web/scenario.js
tests/               pytest suite for the decision core
web/index.html       prototype UI (loads data from scenario.js)
web/prototype.html   single-file build of the UI with the scenario inlined
screenshots/         captured prototype screens and test run
```

## Run

```bash
pip install pytest
python3 -m pytest -v tests          # run the tests
python3 -m core.scenario            # regenerate web/scenario.js
open web/prototype.html             # view the prototype
```
