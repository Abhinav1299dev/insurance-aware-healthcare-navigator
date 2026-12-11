# Changelog

Notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Evaluation harness: hand-annotated gold sets, extraction, retrieval, decision and explanation metrics, and a
  retrieval ablation (hybrid vs BM25 vs dense, with and without query expansion).
- Alembic migrations; existing databases are stamped at the baseline automatically.
- Login throttling per account+IP and per IP (429 with `Retry-After`).
- `/api/admin/llm` with Claude call outcomes; history pages show results as first shown.
- Request IDs (`X-Request-ID`) on every response and log line; JSON logs (`LOG_FORMAT=json`).
- Readiness probe `/api/health/ready`, used by the Docker `HEALTHCHECK`.
- Security headers, including a Content Security Policy for the app.
- Frontend ESLint and Vitest suites; CI runs them, plus a Docker smoke test.
- CodeQL scanning, Dependabot, pre-commit hooks, CONTRIBUTING, SECURITY, issue and PR templates, CODEOWNERS.
- Architecture guide (`docs/ARCHITECTURE.md`) and architecture decision records (`docs/adr`).

### Changed
- Browser sessions use an httpOnly, SameSite=Strict cookie with a CSRF header check, instead of a token in
  `localStorage`. New `POST /api/auth/logout`.
- Outside `APP_ENV=development` the app refuses public JWT secrets and seed passwords.
- The pre-existing disease waiting period defaults to the 36-month IRDAI cap (was 48).
- The Docker image runs as an unprivileged user and trusts proxy headers only from `FORWARDED_ALLOW_IPS`.

### Fixed
- Path traversal when serving frontend files.
- The LLM extraction grounding check accepted numbers that only partly matched the clause text.
- Deleting a policy with saved recommendations failed on PostgreSQL (foreign keys); it now cascades.
- LLM failures were reported as if the LLM were switched off.

## [1.0.0]

- First complete application: policy ingestion and OCR, coverage extraction, eligibility and cost rules, hybrid
  clause retrieval, LambdaRank ranking with SHAP, cited explanations, React frontend and Docker deployment.
