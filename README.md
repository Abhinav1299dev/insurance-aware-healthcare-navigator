# CareNavigator: Insurance-Aware Healthcare Navigator (P51)

[![CI](https://github.com/Abhinav1299dev/insurance-aware-healthcare-navigator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Abhinav1299dev/insurance-aware-healthcare-navigator/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Abhinav1299dev/insurance-aware-healthcare-navigator/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/Abhinav1299dev/insurance-aware-healthcare-navigator/actions/workflows/codeql.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![LightGBM](https://img.shields.io/badge/ranking-LightGBM-2C5E1A)

Capstone project, Group P51, Dr. Vishwanath Karad MIT World Peace University, Pune (2026-27).
Guide: Dr. Reshma Sonar. Team: Abhinav Yadav, Naresh Panjiyar.

**Explainable AI for insurance-aware healthcare navigation.** Upload a health insurance policy PDF and say what
treatment you need. The app recommends hospitals, estimates what you will pay out of pocket at each one, and
explains each ranking with the policy clauses behind it.

## Screenshots

**Hospitals ranked for a knee replacement on a sample policy**, with what the patient would pay at each. Cost counts, and so do things like distance and cashless cover.

![Ranked hospitals with the estimated cost at each](docs/screenshots/results.png)

**Every reason points to a clause in the policy.**

![Explanation of the first hospital, with the cost worked out and each policy check](docs/screenshots/explanation.png)

**The policy PDF, read into fields.** Each one shows its confidence and where it came from.

![Coverage read from the policy](docs/screenshots/policy.png)

| Welcome page | Admin console |
|---|---|
| ![Welcome page](docs/screenshots/welcome.png) | ![Admin console](docs/screenshots/admin.png) |

<p align="center"><img src="docs/screenshots/phone.png" width="300" alt="CareNavigator on a phone"></p>

## What it does

| Module | Implementation |
|---|---|
| M1 Users and requirements | Registration, JWT login, roles (patient, hospital desk, insurer, admin), requirement form |
| M2 Policy processing | PyMuPDF text layer, Tesseract OCR for scanned pages, clause segmentation, rule extractor + optional Claude structured extraction, per-field confidence and source clause, user corrections |
| M3 Matching and cost | Eligibility rules (initial, specific and PED waiting periods, exclusions, network, sum insured) and the out-of-pocket estimator (room-rent proration, sub-limit, deductible, co-pay) |
| M4 Clause retrieval | BM25 + dense (LSA offline, or MiniLM via fastembed), fused with reciprocal rank fusion (k = 60, top 4), procedure-synonym query expansion |
| M5 Ranking and explanation | LightGBM LambdaRank with TreeSHAP contributions; grounded explanation composer; optional Claude rewrite accepted only if a validator confirms every cited clause and rupee figure |
| M6 Platform | FastAPI, SQLAlchemy + Alembic (SQLite or PostgreSQL), httpOnly cookie sessions, audit log, request IDs and structured logs, React (Vite) frontend, Docker |
| Claims workflow | Cashless claim state machine across patient, hospital desk and insurer; IRDAI turnaround clocks; rules-engine assessment that caps approvals; document uploads (magic-byte checked); in-app notifications; per-insurer and per-hospital analytics |
| Patient extras | E-health card with an HMAC-signed QR code and a public verification page; English, Hindi and Marathi interface; Ctrl+K command palette |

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
  observability.py       request IDs, JSON logs
  sample_data.py, seed.py  demo hospitals, policies and accounts
backend/migrations/      Alembic schema migrations
backend/evaluation/      gold annotations, metrics, retrieval ablation
backend/tests/           132 backend tests
frontend/src/            React app (pages/, components/), 29 Vitest tests
docs/adr/                architecture decision records
```

See [the architecture guide](docs/ARCHITECTURE.md) for the design rules and [docs/adr](docs/adr/README.md) for why each design was chosen.

## Run locally

### Windows (two commands)

Needs Python 3.12 (`winget install --id Python.Python.3.12 --scope user`), Node 20+ and Git. From the
repository folder in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # once: packages, .env, frontend build
powershell -ExecutionPolicy Bypass -File scripts\start.ps1   # every time: app at http://localhost:8000
```

Add `-Dev` to `start.ps1` for development (API auto-reload plus the Vite dev server at http://localhost:5173).

### macOS / Linux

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
| Hospital desk (Riverside) | staff@navigator.local | Staff@12345 |
| Claims officer (Suraksha) | claims@navigator.local | Insurer@12345 |
| Admin | admin@navigator.local | Admin@12345 |

Interactive API docs: http://localhost:8000/docs

### Single server

`cd frontend && npm run build`, then start only the API: it serves the built app at http://localhost:8000.

### Docker (PostgreSQL)

```bash
docker compose up --build
```

App at http://localhost:8000. Docker runs with `APP_ENV=production`, so it will not start until you set `JWT_SECRET`
(32+ random characters), `POSTGRES_PASSWORD` and the four `SEED_*_PASSWORD` values (12+ characters) in your shell or
a `.env` file next to `docker-compose.yml`. `ANTHROPIC_API_KEY` is optional. Generate a secret with
`python -c "import secrets; print(secrets.token_urlsafe(48))"`.

### Live deployment (Render, free plan)

`render.yaml` describes the service. In the Render dashboard: **New → Blueprint**, connect this repository, enter
the four `SEED_*_PASSWORD` values (12+ characters each; they are the passwords for the demo accounts) and,
optionally, `ANTHROPIC_API_KEY`, then **Apply**. Render builds the Dockerfile and redeploys on every push to `main`.

On the free plan the service sleeps after 15 minutes idle (the first visit then takes about a minute), and the
database resets to the seeded demo data on each restart. Open the link a couple of minutes before presenting.

## Claude integration

Set `ANTHROPIC_API_KEY` to turn on two optional steps (model `claude-opus-5-5`, set with `LLM_MODEL`):

- coverage extraction with structured output, merged with the rule extractor (agreement raises confidence);
- plain-language explanations, checked by the citation and figure validator before they are shown.

Without a key, the rule extractor and template explanations are used. Everything else works the same.

## Tests and quality checks

```bash
cd backend
../.venv/bin/ruff check . && ../.venv/bin/ruff format --check .
../.venv/bin/python -m pytest -q
../.venv/bin/python -m evaluation.run        # evaluation report

cd ../frontend
npm run lint && npm test && npm run build
```

On every push and pull request, GitHub Actions (`.github/workflows/ci.yml`) runs all of the above, builds the
Docker image, starts it and waits for the readiness probe. CodeQL scans the Python and JavaScript code, and
Dependabot proposes weekly dependency updates. `main` is protected: changes arrive through pull requests from
`develop` with CI passing. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Operations

- **Health:** `GET /api/health` (liveness) and `GET /api/health/ready` (database and ranker; 503 until ready). The
  Docker image uses the readiness probe as its `HEALTHCHECK`.
- **Logs:** every response has an `X-Request-ID`, and the same ID appears on every log line for that request.
  `LOG_FORMAT=json` (the Docker default) writes one JSON object per line.
- **Security:** see [SECURITY.md](SECURITY.md) for reporting and the deployment checklist.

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
