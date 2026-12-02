# CareNavigator: Insurance-Aware Healthcare Navigator (P51)

Capstone project, Group P51, Dr. Vishwanath Karad MIT World Peace University, Pune (2026-27).
Guide: Dr. Reshma Sonar. Team: Abhinav Yadav, Naresh Panjiyar.

**Explainable AI for insurance-aware healthcare navigation.** Upload a health insurance policy PDF and say what
treatment you need. The app recommends hospitals, estimates what you will pay out of pocket at each one, and
explains each ranking with the policy clauses behind it.

## What it does

| Module | Implementation |
|---|---|
| M1 Users and requirements | Registration, JWT login, roles (patient, staff, admin), requirement form |
| M2 Policy processing | PyMuPDF text layer, Tesseract OCR for scanned pages, clause segmentation, rule extractor + optional Claude structured extraction, per-field confidence and source clause, user corrections |
| M3 Matching and cost | Eligibility rules (initial, specific and PED waiting periods, exclusions, network, sum insured) and the out-of-pocket estimator (room-rent proration, sub-limit, deductible, co-pay) |
| M4 Clause retrieval | BM25 + dense (LSA offline, or MiniLM via fastembed), fused with reciprocal rank fusion (k = 60, top 4), procedure-synonym query expansion |
| M5 Ranking and explanation | LightGBM LambdaRank with TreeSHAP contributions; grounded explanation composer; optional Claude rewrite accepted only if a validator confirms every cited clause and rupee figure |
| M6 Platform | FastAPI, SQLAlchemy (SQLite or PostgreSQL), audit log of every API call, React (Vite) frontend, Docker |

The ranker is trained on **synthetic utility-derived labels** until real outcome data exists, and the admin
console says so. User feedback ("was this helpful?") is stored and used when an admin retrains the model.

All hospitals, insurers, prices and policy wordings in the demo data are **fictional**.

## Layout

```
backend/app/
  engine/decision.py     eligibility rules, cost estimate (Eqs. 7.3-7.7)
  engine/catalog.py      procedures and room categories
  services/ingest.py     PDF text, OCR, clause segmentation      (M2)
  services/extract.py    rule + LLM coverage extraction           (M2)
  services/retrieval.py  hybrid BM25 + dense retrieval, RRF       (M4)
  services/ranker.py     LightGBM LambdaRank + TreeSHAP           (M5)
  services/explain.py    explanation composer and validator       (M5)
  services/recommend.py  orchestration                             (M3/M5)
  routers/               auth, policies, recommendations, admin    (M6)
  sample_data.py, seed.py  demo hospitals, policies and accounts
backend/tests/           24 tests (decision core + API)
frontend/src/            React app (pages/, components/)
```

## Run locally

Requires Python 3.12 and Node 20+. On macOS, LightGBM needs `brew install libomp`.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
cp backend/.env.example backend/.env
```

Start the API (it creates the database and seeds demo data on first run):

```bash
.venv/bin/uvicorn app.main:app --app-dir backend --port 8000 --reload
```

Start the frontend in a second terminal:

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5173. Demo accounts (local seed only, set in `.env`):

| Role | Email | Password |
|---|---|---|
| Patient | patient@navigator.local | Patient@12345 |
| Staff | staff@navigator.local | Staff@12345 |
| Admin | admin@navigator.local | Admin@12345 |

Interactive API docs: http://localhost:8000/docs

### Single server

`cd frontend && npm run build`, then start only the API: it serves the built app at http://localhost:8000.

### Docker (PostgreSQL)

```bash
docker compose up --build
```

App at http://localhost:8000. Docker runs with `APP_ENV=production`, so it will not start until you set `JWT_SECRET`
(32+ random characters), `POSTGRES_PASSWORD` and the three `SEED_*_PASSWORD` values (12+ characters) in your shell or
a `.env` file next to `docker-compose.yml`. `ANTHROPIC_API_KEY` is optional. Generate a secret with
`python -c "import secrets; print(secrets.token_urlsafe(48))"`.

## Claude integration

Set `ANTHROPIC_API_KEY` to turn on two optional steps (model `claude-opus-5-5`, set with `LLM_MODEL`):

- coverage extraction with structured output, merged with the rule extractor (agreement raises confidence);
- plain-language explanations, checked by the citation and figure validator before they are shown.

Without a key, the rule extractor and template explanations are used. Everything else works the same.

## Tests

```bash
cd backend
../.venv/bin/ruff check . && ../.venv/bin/ruff format --check .
../.venv/bin/python -m pytest -q
```

GitHub Actions runs the same lint, format and test steps, builds the frontend and builds the Docker image on every push
and pull request (`.github/workflows/ci.yml`).

## Operations

- **Claude status:** `GET /api/admin/llm` (admin) shows successful calls, validator rejections, failures and the last
  error for extraction and explanations. Both steps fall back to rules/templates, so check this after setting a key.
- **History:** saved recommendations always show the results as first shown; the page says so when a fresh run today
  would differ.

## Demo walkthrough

1. Sign in as the patient. Two sample policies are already processed.
2. **My policies → Suraksha Family Health Plus**: extracted coverage with confidence, clauses, "Ask your policy".
3. **Find care**: total knee replacement, age 63, Kothrud, twin sharing. The results show 11 ranked hospitals
   with out-of-pocket estimates. Open "Why this hospital?" to see the explanation, cost breakdown, policy checks,
   SHAP contributions and cited clauses.
4. Repeat with **Arogya Shield Silver**: the 24-month waiting period is not over, so nothing is covered, and the
   result cites the clause.
5. Sign in as the admin for statistics, the ranking model (retrain), users and the audit log.
