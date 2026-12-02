from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.engine.catalog import label
from app.models import Feedback, Hospital, Policy, Recommendation, User
from app.schemas import FeedbackIn, RecommendIn
from app.security import current_user
from app.services import explain
from app.services.recommend import recommend

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def _get(db: Session, rid: int, user: User) -> Recommendation:
    r = db.get(Recommendation, rid)
    if not r or (r.user_id != user.id and user.role not in ("staff", "admin")):
        raise HTTPException(404, "Recommendation not found")
    return r


@router.post("")
def create(body: RecommendIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Policy, body.policy_id)
    if not p or (p.owner_id != user.id and user.role not in ("staff", "admin")):
        raise HTTPException(404, "Policy not found")
    if p.status != "processed":
        raise HTTPException(409, "Policy has not been processed")
    hospitals = db.scalars(select(Hospital)).all()
    req = body.model_dump(mode="json")
    out = recommend(p, list(hospitals), req)
    rec = Recommendation(
        user_id=user.id,
        policy_id=p.id,
        request=req,
        results=out["results"],
        excluded=out["excluded"],
        ranker=out["ranker"],
        latency_ms=out["latency_ms"],
    )
    db.add(rec)
    db.commit()
    return {"id": rec.id, "policy": {"id": p.id, "name": p.name, "insurer": p.insurer}, **out}


@router.get("")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = (
        select(Recommendation)
        .where(Recommendation.user_id == user.id)
        .order_by(Recommendation.created_at.desc())
        .limit(50)
    )
    return [
        {
            "id": r.id,
            "created_at": r.created_at,
            "procedure": r.request.get("procedure"),
            "procedure_label": label(r.request.get("procedure", "")),
            "admission": r.request.get("admission"),
            "policy_id": r.policy_id,
            "count": len(r.results),
            "top": r.results[0]["name"] if r.results else None,
            "top_oop": r.results[0]["cost"]["oop"] if r.results else None,
        }
        for r in db.scalars(q)
    ]


def _signature(results: list[dict]) -> list[tuple]:
    """What the user was shown: order, verdict and out-of-pocket cost per hospital."""
    return [(x["id"], x["verdict"], round(float(x["cost"]["oop"]))) for x in results]


def stored_view(r: Recommendation, p: Policy, hospitals: list[Hospital]) -> dict:
    """The recommendation exactly as it was first shown.

    Results and exclusions come from the database. Evidence and coverage are
    recomputed (they are read-only context), and `changed_since` tells the user
    when a fresh run today would give a different answer, e.g. after a coverage
    correction, a hospital update or a ranker retrain."""
    out = recommend(p, hospitals, r.request)
    changed = _signature(out["results"]) != _signature(r.results)
    out["results"], out["excluded"], out["ranker"] = r.results, r.excluded, r.ranker
    blocked = [e for e in r.excluded if e.get("coverage_block")]
    out["summary"] = (
        {"status": "not_covered", "reason": blocked[0]["reason"], "clause": blocked[0].get("clause")}
        if not r.results and blocked
        else None
    )
    out["latency_ms"] = r.latency_ms
    out["changed_since"] = changed
    return out


@router.get("/{rid}")
def get_one(rid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = _get(db, rid, user)
    p = db.get(Policy, r.policy_id)
    if p is None:
        raise HTTPException(404, "The policy for this recommendation was deleted")
    out = stored_view(r, p, list(db.scalars(select(Hospital)).all()))
    return {
        "id": r.id,
        "created_at": r.created_at,
        "request": r.request,
        "policy": {"id": p.id, "name": p.name, "insurer": p.insurer},
        **out,
    }


@router.get("/{rid}/explain/{hid}")
def explain_one(rid: int, hid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = _get(db, rid, user)
    p = db.get(Policy, r.policy_id)
    if p is None:
        raise HTTPException(404, "The policy for this recommendation was deleted")
    out = stored_view(r, p, list(db.scalars(select(Hospital)).all()))
    item = next((x for x in out["results"] if x["id"] == hid), None)
    if not item:
        raise HTTPException(404, "Hospital not in this recommendation")
    seen, evidence = set(), []
    for rule in [x["rule"] for x in item["rules"]] + ["room_rent", "copay", "sub_limit"]:
        for e in out["evidence"].get(rule, [])[:2]:
            if e["code"] not in seen:
                seen.add(e["code"])
                evidence.append(e)
    clause_codes = {x["clause"] for x in item["rules"] if x["clause"]}
    for c in p.clauses:
        if c.code in clause_codes and c.code not in seen:
            seen.add(c.code)
            evidence.append({"code": c.code, "title": c.title, "page": c.page, "text": c.text, "score": None})
    result = explain.llm_explain(item, out["procedure_label"], evidence, item["explanation"])
    ok, problems = explain.validate(result["text"], seen | clause_codes, explain.allowed_numbers(item))
    return {
        "hospital": item,
        "explanation": result,
        "evidence": evidence,
        "validator": {"passed": ok, "problems": problems or result.get("problems", [])},
    }


@router.post("/{rid}/feedback", status_code=201)
def feedback(rid: int, body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    r = _get(db, rid, user)
    if not any(x["id"] == body.hospital_id for x in r.results):
        raise HTTPException(400, "Hospital not in this recommendation")
    db.add(
        Feedback(
            recommendation_id=r.id,
            user_id=user.id,
            hospital_id=body.hospital_id,
            helpful=body.helpful,
            comment=body.comment,
        )
    )
    db.commit()
    return {"ok": True}
