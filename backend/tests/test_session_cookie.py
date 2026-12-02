"""Browser sessions: httpOnly cookie, CSRF header for unsafe requests, logout."""

import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_URL=f"sqlite:///{_tmp}/cookie.db", UPLOAD_DIR=f"{_tmp}/up", MODEL_DIR=f"{_tmp}/models", LLM_ENABLED="off"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.security import CSRF_HEADER, CSRF_VALUE, SESSION_COOKIE  # noqa: E402

PATIENT = {"email": "patient@navigator.local", "password": "Patient@12345"}
CSRF = {CSRF_HEADER: CSRF_VALUE}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_login_sets_httponly_strict_cookie(client):
    r = client.post("/api/auth/login", json=PATIENT)
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    low = cookie.lower()
    assert "httponly" in low and "samesite=strict" in low and "path=/api" in low and "max-age=" in low


def test_cookie_authenticates_reads(client):
    assert client.get("/api/auth/me").status_code == 401
    client.post("/api/auth/login", json=PATIENT)
    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["email"] == PATIENT["email"]


def test_unsafe_cookie_request_needs_csrf_header(client):
    client.post("/api/auth/login", json=PATIENT)
    body = {"procedure": "cataract", "policy_id": 1}
    assert client.post("/api/recommendations", json=body).status_code == 403
    r = client.post("/api/recommendations", json=body, headers=CSRF)
    assert r.status_code != 403


def test_bearer_requests_need_no_csrf_header(client):
    token = client.post("/api/auth/login", json=PATIENT).json()["access_token"]
    client.cookies.clear()
    r = client.patch("/api/policies/999/coverage", json={}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 404  # authenticated; the policy just doesn't exist


def test_bearer_header_wins_over_cookie(client):
    client.post("/api/auth/login", json=PATIENT)  # cookie for the patient
    admin = client.post("/api/auth/login", json={"email": "admin@navigator.local", "password": "Admin@12345"})
    client.cookies.clear()
    client.post("/api/auth/login", json=PATIENT)
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer " + admin.json()["access_token"]})
    assert r.json()["role"] == "admin"


def test_logout_clears_cookie(client):
    client.post("/api/auth/login", json=PATIENT)
    r = client.post("/api/auth/logout")
    assert r.status_code == 204
    assert f'{SESSION_COOKIE}=""' in r.headers["set-cookie"] or "max-age=0" in r.headers["set-cookie"].lower()
    assert client.get("/api/auth/me").status_code == 401


def test_tampered_cookie_rejected(client):
    client.cookies.set(SESSION_COOKIE, "not-a-jwt", path="/api")
    assert client.get("/api/auth/me").status_code == 401
