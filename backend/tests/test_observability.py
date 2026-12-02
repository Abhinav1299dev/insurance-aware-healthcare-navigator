"""Request IDs, structured logs and health probes."""

import json
import logging
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_URL=f"sqlite:///{_tmp}/obs.db", UPLOAD_DIR=f"{_tmp}/up", MODEL_DIR=f"{_tmp}/models", LLM_ENABLED="off"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.observability import JsonFormatter, RequestIdFilter, request_id_var, resolve_request_id  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_request_id_generated_and_echoed(client):
    r = client.get("/api/health")
    rid = r.headers["X-Request-ID"]
    assert len(rid) == 32 and rid.isalnum()
    assert client.get("/api/health").headers["X-Request-ID"] != rid


def test_caller_request_id_kept_when_safe(client):
    assert client.get("/api/health", headers={"X-Request-ID": "trace-abc.123"}).headers["X-Request-ID"] == (
        "trace-abc.123"
    )


@pytest.mark.parametrize("bad", ["has space", "x" * 65, "new\nline", "<script>"])
def test_unsafe_request_id_replaced(bad):
    assert resolve_request_id(bad) != bad


def test_request_id_on_error_responses(client):
    r = client.get("/api/policies")  # 401 without a token
    assert r.status_code == 401 and r.headers["X-Request-ID"]


def test_readiness_ok(client):
    r = client.get("/api/health/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready", "checks": {"database": "ok", "ranker": "ok"}}


def test_readiness_reports_database_failure(client, monkeypatch):
    import app.main as main

    class Broken:
        def __enter__(self):
            raise RuntimeError("db down")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(main, "SessionLocal", lambda: Broken())
    r = client.get("/api/health/ready")
    assert r.status_code == 503
    assert r.json()["checks"]["database"] == "unavailable"


def test_json_log_line_carries_request_id():
    rec = logging.LogRecord("access", logging.INFO, __file__, 1, "GET %s", ("/api/x",), None)
    rec.status = 200
    token = request_id_var.set("rid-1")
    try:
        RequestIdFilter().filter(rec)
    finally:
        request_id_var.reset(token)
    out = json.loads(JsonFormatter().format(rec))
    assert out["request_id"] == "rid-1"
    assert out["message"] == "GET /api/x"
    assert out["status"] == 200 and out["level"] == "INFO"


def test_security_headers_on_api_responses(client):
    h = client.get("/api/health").headers
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert h["Referrer-Policy"] == "strict-origin-when-cross-origin"
    csp = h["Content-Security-Policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert "unsafe-eval" not in csp


def test_api_docs_keep_working_without_csp(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "Content-Security-Policy" not in r.headers
    assert r.headers["X-Content-Type-Options"] == "nosniff"
