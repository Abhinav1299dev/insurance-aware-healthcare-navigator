# CareNavigator (P51): insurance-aware healthcare navigation

B.Tech CSE capstone, MIT-WPU 2026-27, guide Dr. Reshma Sonar. A patient uploads a health insurance policy PDF and
names a treatment. The app recommends hospitals, estimates the out-of-pocket cost at each one, and explains every
ranking with the policy clauses behind it.

## Architecture (module map)

| Module | Code | Role |
|---|---|---|
| M1 Users | `routers/auth.py`, `security.py`, `services/ratelimit.py` | JWT auth, roles, login throttling |
| M2 Policy processing | `services/ingest.py`, `services/extract.py`, `services/policies.py` | PDF/OCR → clauses → structured coverage, each with a confidence and a source clause |
| M3 Eligibility and cost | `engine/decision.py`, `services/recommend.py` | Deterministic rules and an out-of-pocket estimator |
| M4 Retrieval | `services/retrieval.py` | BM25 + dense retrieval, reciprocal rank fusion, synonym expansion |
| M5 Ranking and explanation | `services/ranker.py`, `services/explain.py` | LightGBM LambdaRank + TreeSHAP; cited explanations checked by a validator |
| M6 Platform | `main.py`, `routers/`, `db.py`, `migrations/`, `frontend/` | FastAPI, SQLAlchemy + Alembic, audit log, React |
| Evaluation | `backend/evaluation/` | Gold annotations, metrics, ablations |

The reasons behind each design are recorded in `docs/adr/`. Read the relevant ADR before changing a design.

## Rules for changes

- **No LLM in coverage decisions.** Eligibility and cost come only from `engine/decision.py`. The LLM may help
  extract coverage (checked against the clause text) and rephrase explanations (citations and rupee figures checked).
- **Every user-facing claim is grounded**, either as a computed figure or as a cited clause. Keep the validators strict.
- **Be honest about data.** The sample policies and hospitals are fictional, and the ranker trains on synthetic labels.
  Never present them as real results.
- **Never tune the extractor or retrieval to a specific gold policy.** The sample gold set is only a regression gate.
- For a schema change, run `alembic revision --autogenerate -m "..."`, review the generated file, and commit it together with the model change.
- Regulatory defaults live in `engine/decision.py` together with their source (e.g. an IRDAI circular).

## Commands (from `backend/`, Python 3.12)

```bash
ruff check . && ruff format --check .   # lint + format (CI enforces)
python -m pytest -q                      # tests (CI enforces)
python -m evaluation.run                 # evaluation report → evaluation/results/report.md
alembic upgrade head                     # migrations (also run automatically on start)
uvicorn app.main:app --app-dir . --reload
```

Frontend: `cd frontend && npm ci && npm run dev` (build: `npm run build`).

## Conventions

- Use type hints everywhere. Keep small pure functions in `engine/` and do I/O at the edges (`routers/`, `services/policies.py`).
- Every bug fix comes with a regression test. Commit messages say what changed and why.
- `APP_ENV=development` allows the demo secrets; any other value refuses them.
