# Contributing

## Branches

| Branch | Purpose |
|---|---|
| `main` | Stable, demo-ready code. Protected: changes arrive only through a pull request, and CI must pass. |
| `develop` | Integration branch. Day-to-day work lands here. |
| `feature/<short-name>`, `fix/<short-name>` | Optional short-lived branches off `develop` for larger changes. |

To release, open a pull request from `develop` into `main`, let CI pass, merge it, and tag the release (`vX.Y.Z`).

## Before you push

From `backend/` (Python 3.12):

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
python -m pytest -q
```

From `frontend/`:

```bash
npm ci
npm run lint && npm test && npm run build
```

`pre-commit install` (from the repository root) runs the formatters automatically on each commit.

## Commits

- Each commit is one logical change, written as an imperative subject line of 72 characters or fewer
  ("Add login throttling", not "changes").
- The body says **why** the change was made, when that isn't obvious.
- Every bug fix includes a test that fails without the fix.
- A database model change includes its Alembic migration (`alembic revision --autogenerate -m "..."`).

## Design rules

Read [the architecture guide](docs/ARCHITECTURE.md) and the [design decision records](docs/adr/README.md) first. In particular, coverage
decisions are made only by the deterministic rules in `backend/app/engine/decision.py`, never by an LLM.
