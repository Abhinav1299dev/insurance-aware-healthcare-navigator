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


PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def test_uploads_notifications_and_analytics(client, users):
    p, s, i = users["patient"], users["staff"], users["insurer"]
    for h in (p, s, i):
        client.post("/api/notifications/read", headers=h, json={})
    rec = recommend(client, p, "hernia_repair")
    cid = intimate(client, p, rec["id"], "H01").json()["id"]

    # the desk hears about the new intimation; the patient (the actor) does not
    n = client.get("/api/notifications", headers=s).json()
    assert n["unread"] >= 1 and n["items"][0]["link"] == f"/claims/{cid}"
    assert client.get("/api/notifications", headers=p).json()["unread"] == 0

    # uploads: magic bytes are checked, a checklist file ticks that document, the insurer cannot upload
    kind = REQUIRED_DOCS[0]
    up = lambda h, data, k=kind: client.post(  # noqa: E731
        f"/api/claims/{cid}/files", headers=h, data={"kind": k}, files={"file": ("card.pdf", data, "application/pdf")}
    )
    assert up(p, b"MZ fake exe").status_code == 415
    assert up(p, PDF, "Not a kind").status_code == 422
    assert up(i, PDF).status_code == 403
    c = up(p, PDF).json()
    assert kind in c["documents"] and c["files"][0]["filename"] == "card.pdf"
    fid = c["files"][0]["id"]
    for h in (s, i):  # the desk and the insurer both read it
        r = client.get(f"/api/claims/{cid}/files/{fid}", headers=h)
        assert r.status_code == 200 and r.content == PDF and r.headers["content-type"] == "application/pdf"
    assert client.get(f"/api/claims/{cid}/files/{fid + 999}", headers=s).status_code == 404

    # mark read
    client.post("/api/notifications/read", headers=s, json={})
    assert client.get("/api/notifications", headers=s).json()["unread"] == 0

    # analytics: the desk sees a per-insurer breakdown, the insurer a per-hospital one
    st = client.get("/api/claims/stats", headers=s).json()
    assert st["by_insurer"] and "by_hospital" not in st
    assert "approval_rate" in st
    si = client.get("/api/claims/stats", headers=i).json()
    assert "by_insurer" not in si and all("total" in r for r in si["by_hospital"])
    act(client, p, cid, "cancel")


def test_health_card_and_public_verification(client, users):
    p = users["patient"]
    pid = next(x["id"] for x in client.get("/api/policies", headers=p).json() if "Suraksha" in x["name"])
    card = client.get(f"/api/policies/{pid}/card", headers=p).json()
    assert card["sum_insured"] > 0 and card["card_number"] and card["token"].startswith(f"{pid}-")
    anon = TestClient(app)
    v = anon.get(f"/api/verify/{card['token']}").json()
    assert v["valid"] and v["card_number"] == card["card_number"] and v["insurer"] == card["insurer"]
    assert len(v["holder"]) <= len(card["holder"])  # surname reduced to an initial
    forged = card["token"][:-1] + ("0" if card["token"][-1] != "0" else "1")
    assert anon.get(f"/api/verify/{forged}").status_code == 404
    assert anon.get("/api/verify/abc").status_code == 404
    assert client.get(f"/api/policies/{pid}/card", headers=users["insurer"]).status_code == 404


def test_promoted_users_need_an_organisation(client, users):
    a = users["admin"]
    r = client.post(
        "/api/auth/register", json={"name": "New Officer", "email": "officer2@example.com", "password": "Officer@12345"}
    )
    assert r.status_code in (200, 201), r.text
    client.cookies.clear()
    uid = r.json()["user"]["id"]
    # promoting without a company is refused; with another company the officer sees none of Suraksha's claims
    assert client.patch(f"/api/admin/users/{uid}", headers=a, json={"role": "insurer"}).status_code == 422
    assert (
        client.patch(f"/api/admin/users/{uid}", headers=a, json={"role": "staff", "hospital_id": "NOPE"}).status_code
        == 422
    )
    r = client.patch(f"/api/admin/users/{uid}", headers=a, json={"role": "insurer", "insurer": "Other Health Co"})
    assert r.status_code == 200 and r.json()["insurer"] == "Other Health Co"
    h = login(client, "officer2@example.com", "Officer@12345")
    assert client.get("/api/claims", headers=h).json() == []
    orgs = client.get("/api/admin/organisations", headers=a).json()
    assert any(x["id"] == "H01" for x in orgs["hospitals"]) and orgs["insurers"]
    # moving back to patient clears the organisation
    r = client.patch(f"/api/admin/users/{uid}", headers=a, json={"role": "patient"})
    assert r.json()["insurer"] is None


def test_no_approval_without_an_assessment_and_policy_with_claims_is_kept(client, users, monkeypatch):
    p, s, i = users["patient"], users["staff"], users["insurer"]
    rec = recommend(client, p, "cataract")
    cid = intimate(client, p, rec["id"], "H01").json()["id"]
    client.put(f"/api/claims/{cid}/documents", headers=s, json={"documents": list(REQUIRED_DOCS)})
    assert act(client, s, cid, "submit").status_code == 200
    from app.routers import claims as router

    monkeypatch.setattr(router.svc, "assess", lambda *a, **k: {"available": False, "reason": "package removed"})
    r = act(client, i, cid, "approve", amount=99_000_000)
    assert r.status_code == 409 and "package removed" in r.json()["detail"]
    monkeypatch.undo()

    pid = client.get(f"/api/claims/{cid}", headers=p).json()["policy_id"]
    r = client.delete(f"/api/policies/{pid}", headers=p)
    assert r.status_code == 409 and "claim" in r.json()["detail"]
    assert client.get(f"/api/claims/{cid}", headers=i).status_code == 200

    # cancelling before the decision voids the clock instead of counting as "met"
    before = client.get("/api/claims/stats", headers=i).json()
    assert act(client, p, cid, "cancel").status_code == 200
    after = client.get("/api/claims/stats", headers=i).json()
    assert after["sla_met_pct"] == before["sla_met_pct"]
    titles = [n["title"] for n in client.get("/api/notifications", headers=s).json()["items"]]
    assert any("cancelled" in t for t in titles)


def test_sum_insured_committed_to_other_claims_is_shown(client, users):
    from app.db import SessionLocal
    from app.engine import claims as C
    from app.models import Claim
    from app.services.claims import committed_elsewhere

    p = users["patient"]
    rec = recommend(client, p, "appendectomy")
    first = intimate(client, p, rec["id"], "H01").json()["id"]
    with SessionLocal() as db:  # setup: the first claim has been approved for 10,000
        c = db.get(Claim, first)
        before = committed_elsewhere(db, c)
        c.status, c.approved_amount = C.APPROVED, 10_000
        db.commit()
    rec2 = recommend(client, p, "tonsillectomy")
    second = intimate(client, p, rec2["id"], "H01").json()
    with SessionLocal() as db:
        assert committed_elsewhere(db, db.get(Claim, second["id"])) == before + 10_000
    flags = [f["text"] for f in second["assessment"]["flags"]]
    assert any("already committed to other claims" in t and "₹" in t for t in flags)
    act(client, p, second["id"], "cancel")


@pytest.mark.parametrize("tok", ["1-éé", "²-abc", "1-" + "g" * 20, "-" * 30, "99999999999-" + "0" * 20, ""])
def test_verify_rejects_malformed_tokens_cleanly(client, tok):
    assert TestClient(app).get(f"/api/verify/{tok}").status_code == 404
