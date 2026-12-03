"""API tests: auth/RBAC, policy extraction (M2), retrieval (M4), recommendation,
explanation validator (M5) and audit logging (M6). Uses a temporary database."""

import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_URL=f"sqlite:///{_tmp}/test.db", UPLOAD_DIR=f"{_tmp}/up", MODEL_DIR=f"{_tmp}/models", LLM_ENABLED="off"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.sample_data import POLICY_A, make_pdf  # noqa: E402
from app.services import explain, retrieval  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def login(c, email, pw):
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    c.cookies.clear()  # these tests use bearer tokens; cookie sessions are tested in test_session_cookie.py
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="module")
def patient(client):
    return login(client, "patient@navigator.local", "Patient@12345")


@pytest.fixture(scope="module")
def admin(client):
    return login(client, "admin@navigator.local", "Admin@12345")


def policy_id(client, h, name):
    return next(p["id"] for p in client.get("/api/policies", headers=h).json() if name in p["name"])


def test_auth_required_and_bad_password(client):
    assert client.get("/api/policies").status_code == 401
    assert (
        client.post("/api/auth/login", json={"email": "patient@navigator.local", "password": "wrong"}).status_code
        == 401
    )


def test_register_and_duplicate(client):
    body = {"name": "Test User", "email": "test.user@example.com", "password": "longenough1", "age": 30}
    assert client.post("/api/auth/register", json=body).status_code == 201
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_rbac_patient_blocked_from_admin(client, patient, admin):
    assert client.get("/api/admin/users", headers=patient).status_code == 403
    assert client.get("/api/admin/users", headers=admin).status_code == 200


def test_seeded_policy_extraction(client, patient):
    p = client.get(f"/api/policies/{policy_id(client, patient, 'Suraksha')}", headers=patient).json()
    c = p["coverage"]
    assert p["status"] == "processed"
    assert c["sum_insured"] == 500000 and c["room_rent_pct"] == 0.01 and c["copay_pct"] == 0.1
    assert c["copay_min_age"] == 60 and c["specific_waits"]["knee_replacement"] == 24
    assert c["sub_limits"]["knee_replacement"] == 150000 and c["exclusions"] == ["cosmetic_surgery"]
    assert p["confidence"]["_evidence"]["specific_waits"] == "C-21"


def test_upload_rejects_non_pdf_and_accepts_pdf(client, patient):
    r = client.post("/api/policies", headers=patient, files={"file": ("x.pdf", b"hello", "application/pdf")})
    assert r.status_code == 415
    r = client.post("/api/policies", headers=patient, files={"file": ("p.pdf", make_pdf(POLICY_A), "application/pdf")})
    assert r.status_code == 201 and r.json()["coverage"]["sum_insured"] == 500000


def test_hybrid_search_finds_waiting_clause(client, patient):
    pid = policy_id(client, patient, "Suraksha")
    r = client.get(
        f"/api/policies/{pid}/search", params={"q": "waiting period for knee replacement"}, headers=patient
    ).json()
    assert "C-21" in [x["code"] for x in r["results"]] and len(r["results"]) == 4
    # the query the rule engine issues for this rule must put the clause first
    q = retrieval.query_for("specific_waiting_period", "Total knee replacement")
    r = client.get(f"/api/policies/{pid}/search", params={"q": q}, headers=patient).json()
    assert r["results"][0]["code"] == "C-21"


def test_recommend_rank_cost_and_explain(client, patient):
    pid = policy_id(client, patient, "Suraksha")
    r = client.post(
        "/api/recommendations",
        headers=patient,
        json={
            "policy_id": pid,
            "procedure": "knee_replacement",
            "admission": "2027-01-18",
            "age": 63,
            "area": "Kothrud",
            "room_category": "twin",
            "budget": 100000,
        },
    ).json()
    res = r["results"]
    assert res and [x["rank"] for x in res] == list(range(1, len(res) + 1))
    for x in res:
        assert x["base"] + sum(x["contrib"].values()) == pytest.approx(x["score"], abs=1e-3)
        assert x["cost"]["claim"] <= 150000 * 0.9 + 1  # sub-limit then 10% co-pay
    assert all(e["reason"].startswith("Does not offer") for e in r["excluded"] if not e.get("coverage_block"))
    e = client.get(f"/api/recommendations/{r['id']}/explain/{res[0]['id']}", headers=patient).json()
    assert e["validator"]["passed"] and "[C-31]" in e["explanation"]["text"]
    assert (
        client.post(
            f"/api/recommendations/{r['id']}/feedback",
            headers=patient,
            json={"hospital_id": res[0]["id"], "helpful": True},
        ).status_code
        == 201
    )


def test_waiting_period_blocks_all(client, patient):
    pid = policy_id(client, patient, "Arogya")
    r = client.post(
        "/api/recommendations",
        headers=patient,
        json={"policy_id": pid, "procedure": "knee_replacement", "admission": "2027-01-18", "age": 63},
    ).json()
    assert r["results"] == [] and r["summary"]["status"] == "not_covered"


def test_excluded_procedure(client, patient):
    pid = policy_id(client, patient, "Suraksha")
    r = client.post(
        "/api/recommendations",
        headers=patient,
        json={"policy_id": pid, "procedure": "cosmetic_surgery", "admission": "2027-01-18", "age": 35},
    ).json()
    assert r["results"] == [] and r["summary"]["clause"] == "C-40"


def test_validator_rejects_uncited_numbers_and_codes():
    item = {
        "cost": {
            "bill": 224000,
            "after_proration": 224000,
            "after_sub_limit": 150000,
            "after_deductible": 150000,
            "claim": 135000,
            "oop": 89000,
        },
        "room_rent": 4500,
        "room_limit": 5000,
        "sum_insured": 500000,
    }
    nums = explain.allowed_numbers(item)
    assert explain.validate("You pay ₹89,000 [C-27].", {"C-27"}, nums)[0]
    assert not explain.validate("You pay ₹70,000 [C-27].", {"C-27"}, nums)[0]
    assert not explain.validate("You pay ₹89,000 [C-99].", {"C-27"}, nums)[0]
    assert not explain.validate("You pay ₹89,000.", {"C-27"}, nums)[0]


def test_coverage_correction_and_audit(client, patient, admin):
    pid = policy_id(client, patient, "Suraksha")
    p = client.patch(f"/api/policies/{pid}/coverage", headers=patient, json={"si_used": 100000}).json()
    assert p["coverage"]["si_used"] == 100000 and p["confidence"]["si_used"] == 1.0
    log = client.get("/api/admin/audit", headers=admin).json()
    assert any(a["action"] == "recommend" for a in log) and any(a["action"] == "login" for a in log)


def test_history_shows_results_as_first_shown(client, patient):
    up = client.post(
        "/api/policies",
        headers=patient,
        data={"name": "History check"},
        files={"file": ("h.pdf", make_pdf(POLICY_A), "application/pdf")},
    ).json()
    body = {"policy_id": up["id"], "procedure": "knee_replacement", "admission": "2027-01-18", "age": 63}
    first = client.post("/api/recommendations", headers=patient, json=body).json()
    again = client.get(f"/api/recommendations/{first['id']}", headers=patient).json()
    assert again["results"] == first["results"] and again["changed_since"] is False

    # a coverage correction changes what a new run would say, but not the stored history
    client.patch(f"/api/policies/{up['id']}/coverage", headers=patient, json={"sum_insured": 100000})
    later = client.get(f"/api/recommendations/{first['id']}", headers=patient).json()
    assert later["results"] == first["results"] and later["changed_since"] is True
    hid = first["results"][0]["id"]
    e = client.get(f"/api/recommendations/{first['id']}/explain/{hid}", headers=patient).json()
    assert e["hospital"]["cost"] == first["results"][0]["cost"]


def test_llm_status_is_admin_only(client, patient, admin):
    assert client.get("/api/admin/llm", headers=patient).status_code == 403
    r = client.get("/api/admin/llm", headers=admin).json()
    assert r["enabled"] is False and set(r["steps"]) == {"extract", "explain"}


def test_ranker_info(client, admin):
    r = client.get("/api/admin/ranker", headers=admin).json()
    assert r["kind"] == "lightgbm" and r["meta"]["valid_ndcg_at_3"] > 0.8


def test_login_is_throttled_after_repeated_failures(client):
    from app.routers.auth import login_limiter

    login_limiter.clear()
    body = {"name": "Throttle", "email": "throttle@example.com", "password": "correct-horse-1", "age": 40}
    assert client.post("/api/auth/register", json=body).status_code == 201
    bad = {"email": body["email"], "password": "wrong-password"}
    for _ in range(login_limiter.max_failures):
        assert client.post("/api/auth/login", json=bad).status_code == 401
    r = client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    login_limiter.clear()
    assert (
        client.post("/api/auth/login", json={"email": body["email"], "password": body["password"]}).status_code == 200
    )


def test_deleting_a_policy_removes_its_recommendations(client, patient):
    up = client.post(
        "/api/policies", headers=patient, files={"file": ("d.pdf", make_pdf(POLICY_A), "application/pdf")}
    ).json()
    rec = client.post(
        "/api/recommendations",
        headers=patient,
        json={"policy_id": up["id"], "procedure": "knee_replacement", "admission": "2027-01-18", "age": 63},
    ).json()
    hid = rec["results"][0]["id"]
    fb = {"hospital_id": hid, "helpful": True}
    r = client.post(f"/api/recommendations/{rec['id']}/feedback", headers=patient, json=fb)
    assert r.status_code == 201
    r = client.delete(f"/api/policies/{up['id']}", headers=patient)
    assert r.status_code == 204
    assert client.get(f"/api/recommendations/{rec['id']}", headers=patient).status_code == 404


def test_meta_offers_demo_accounts_only_in_development(client, monkeypatch):
    from app.config import get_settings

    assert client.get("/api/meta").json()["demo_accounts"] is True
    monkeypatch.setattr(get_settings(), "app_env", "production")
    assert client.get("/api/meta").json()["demo_accounts"] is False


def test_cover_timeline_endpoint(client, patient):
    pid = policy_id(client, patient, "Arogya")
    t = client.get(f"/api/policies/{pid}/timeline", headers=patient).json()
    knee = next(x for x in t["items"] if x["procedure"] == "knee_replacement")
    assert knee["status"] == "waiting" and knee["clause"] == "S-7"
    assert client.get("/api/policies/999999/timeline", headers=patient).status_code == 404


def test_hospital_profile(client, patient):
    p = client.get("/api/hospitals/H01", headers=patient).json()
    assert p["name"].startswith("Riverside") and p["packages"] and p["departments"]
    assert [r["rent"] for r in p["rooms"]] == sorted(r["rent"] for r in p["rooms"])
    assert any(f["name"].startswith("Insurance") and f["available"] for f in p["facilities"])
    assert client.get("/api/hospitals/NOPE", headers=patient).status_code == 404


def test_results_include_room_options(client, patient):
    pid = policy_id(client, patient, "Suraksha")
    r = client.post(
        "/api/recommendations",
        headers=patient,
        json={"policy_id": pid, "procedure": "hernia_repair", "admission": "2027-01-18", "age": 45},
    ).json()
    top = r["results"][0]
    chosen = next(o for o in top["room_options"] if o["category"] == top["room_category"])
    assert chosen["oop"] == pytest.approx(top["cost"]["oop"], abs=0.01)
