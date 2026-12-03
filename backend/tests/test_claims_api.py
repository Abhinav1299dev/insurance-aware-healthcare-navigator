"""Cashless claim workflow across the three parties: patient, hospital desk and insurer."""

import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_URL=f"sqlite:///{_tmp}/claims.db", UPLOAD_DIR=f"{_tmp}/up", MODEL_DIR=f"{_tmp}/models", LLM_ENABLED="off"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.engine.claims import REQUIRED_DOCS  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def login(c, email, pw):
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    c.cookies.clear()
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="module")
def users(client):
    return {
        "patient": login(client, "patient@navigator.local", "Patient@12345"),
        "staff": login(client, "staff@navigator.local", "Staff@12345"),
        "insurer": login(client, "claims@navigator.local", "Insurer@12345"),
        "admin": login(client, "admin@navigator.local", "Admin@12345"),
    }


def recommend(client, h, procedure="knee_replacement"):
    pid = next(p["id"] for p in client.get("/api/policies", headers=h).json() if "Suraksha" in p["name"])
    body = {"policy_id": pid, "procedure": procedure, "admission": "2027-01-18", "age": 63, "area": "Kothrud"}
    return client.post("/api/recommendations", headers=h, json=body).json()


def act(client, h, cid, action, **body):
    return client.post(f"/api/claims/{cid}/actions", headers=h, json={"action": action, **body})


def intimate(client, h, rid, hid):
    return client.post("/api/claims", headers=h, json={"recommendation_id": rid, "hospital_id": hid})


def test_full_cashless_journey(client, users):
    p, s, i = users["patient"], users["staff"], users["insurer"]
    rec = recommend(client, p)
    top = rec["results"][0]
    assert top["id"] == "H01" and top["cashless"]

    r = intimate(client, p, rec["id"], "H01")
    assert r.status_code == 201, r.text
    claim = r.json()
    cid = claim["id"]
    assert claim["number"].startswith("CL-") and claim["status"] == "intimated"
    assert [a["action"] for a in claim["actions"]] == ["cancel"]
    assert intimate(client, p, rec["id"], "H01").status_code == 409

    # hospital desk: cannot send without documents, then confirms them and sends
    assert act(client, s, cid, "submit").status_code == 409
    client.put(f"/api/claims/{cid}/documents", headers=s, json={"documents": [*REQUIRED_DOCS, "Not a document"]})
    c = act(client, s, cid, "submit").json()
    assert c["status"] == "preauth_submitted" and "Not a document" not in c["documents"]
    assert c["sla"][-1]["running"] and c["sla"][-1]["limit_min"] == 60

    # insurer: the assessment recommends the rules-engine amount; more is refused
    c = client.get(f"/api/claims/{cid}", headers=i).json()
    a = c["assessment"]
    assert a["recommendation"] == "approve" and a["payable"] == pytest.approx(top["cost"]["claim"])
    assert any("sub-limit" in f["text"] for f in a["flags"])
    assert act(client, i, cid, "approve", amount=a["payable"] + 10000).status_code == 409
    assert act(client, s, cid, "approve", amount=1000).status_code == 409  # the desk cannot approve
    assert act(client, i, cid, "query", note="Please share the knee X-ray").json()["status"] == "query"
    assert act(client, s, cid, "respond", note="X-ray attached").json()["status"] == "preauth_submitted"
    c = act(client, i, cid, "approve", amount=a["payable"], note="As per policy").json()
    assert c["status"] == "approved" and c["approved_amount"] == pytest.approx(a["payable"])

    # discharge with a higher final bill, then settlement against the final-bill assessment
    c = act(client, s, cid, "discharge", amount=240000).json()
    assert c["status"] == "final_submitted" and c["assessment"]["basis"] == "final bill"
    c = act(client, i, cid, "settle", amount=c["assessment"]["payable"]).json()
    assert c["status"] == "settled" and len(c["events"]) == 7 and not c["open"]

    stats = client.get("/api/claims/stats", headers=i).json()
    assert stats["total"] >= 1 and stats["sla_met_pct"] == 100
    assert client.get("/api/claims/stats", headers=p).status_code == 403


def test_visibility_and_reimbursement_only_hospitals(client, users):
    p = users["patient"]
    rec = recommend(client, p, "hernia_repair")
    reimb = next((x for x in rec["results"] if not x["cashless"]), None)
    if reimb:
        assert intimate(client, p, rec["id"], reimb["id"]).status_code == 400
    other = next(x for x in rec["results"] if x["cashless"] and x["id"] != "H01")
    cid = intimate(client, p, rec["id"], other["id"]).json()["id"]
    # the Riverside desk does not see another hospital's claim; the admin does
    assert client.get(f"/api/claims/{cid}", headers=users["staff"]).status_code == 404
    assert client.get(f"/api/claims/{cid}", headers=users["admin"]).status_code == 200
    assert act(client, p, cid, "cancel").json()["status"] == "cancelled"
    # someone else's recommendation cannot be claimed
    assert intimate(client, users["staff"], rec["id"], "H01").status_code == 404
