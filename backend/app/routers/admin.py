from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.engine.catalog import PROCEDURES, ROOM_CATEGORIES
from app.models import AuditLog, Feedback, Hospital, Policy, Recommendation, User
from app.schemas import HospitalIn, HospitalOut, RoleUpdate, UserOut
from app.security import current_user, require_role
from app.services import llm_status
from app.services.hospital_profile import profile
from app.services.ingest import ocr_available
from app.services.ranker import FEATURES, ranker
from app.services.recommend import AREAS

router = APIRouter(prefix="/api", tags=["admin"])
staff = require_role("staff", "admin")
admin = require_role("admin")


@router.get("/meta")
def meta():
    s = get_settings()
    return {
        "procedures": [{"id": k, **{x: v[x] for x in ("label", "specialty")}} for k, v in PROCEDURES.items()],
        "rooms": [{"id": k, "label": v} for k, v in ROOM_CATEGORIES.items()],
        "areas": sorted(AREAS),
        "llm": s.use_llm,
        "llm_model": s.llm_model if s.use_llm else None,
        "ocr": ocr_available(),
        "ranker": ranker.kind,
        "dense_backend": s.dense_backend,
        # The built-in demo passwords only work in development; elsewhere the login page hides them.
        "demo_accounts": s.is_development,
    }


@router.get("/hospitals", response_model=list[HospitalOut])
def hospitals(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Hospital).order_by(Hospital.name)).all()


@router.get("/hospitals/{hid}")
def hospital_profile(hid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = db.get(Hospital, hid)
    if not h:
        raise HTTPException(404, "Hospital not found")
    return profile(h)


@router.put("/hospitals/{hid}", response_model=HospitalOut)
def upsert_hospital(hid: str, body: HospitalIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    if hid != body.id:
        raise HTTPException(400, "id mismatch")
    h = db.get(Hospital, hid) or Hospital(id=hid)
    for k, v in body.model_dump().items():
        setattr(h, k, v)
    db.add(h)
    db.commit()
    return h


@router.delete("/hospitals/{hid}", status_code=204)
def delete_hospital(hid: str, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = db.get(Hospital, hid)
    if not h:
        raise HTTPException(404, "Not found")
    db.delete(h)
    db.commit()


@router.get("/admin/stats")
def stats(user: User = Depends(staff), db: Session = Depends(get_db)):
    c = lambda m: db.scalar(select(func.count()).select_from(m))  # noqa: E731
    lat = db.scalars(select(Recommendation.latency_ms)).all()
    lat_sorted = sorted(lat)
    p95 = lat_sorted[int(0.95 * (len(lat_sorted) - 1))] if lat_sorted else None
    fb = db.scalars(select(Feedback.helpful)).all()
    by_proc: dict[str, int] = {}
    for r in db.scalars(select(Recommendation.request)).all():
        by_proc[r.get("procedure")] = by_proc.get(r.get("procedure"), 0) + 1
    return {
        "users": c(User),
        "policies": c(Policy),
        "hospitals": c(Hospital),
        "recommendations": c(Recommendation),
        "feedback": len(fb),
        "helpful_rate": round(sum(fb) / len(fb), 3) if fb else None,
        "latency_ms_p95": p95,
        "latency_ms_avg": round(sum(lat) / len(lat), 1) if lat else None,
        "by_procedure": by_proc,
        "policies_by_method": dict(
            db.execute(select(Policy.extracted_by, func.count()).group_by(Policy.extracted_by)).all()
        ),
    }


@router.get("/admin/users", response_model=list[UserOut])
def users(user: User = Depends(admin), db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.id)).all()


@router.patch("/admin/users/{uid}", response_model=UserOut)
def set_role(uid: int, body: RoleUpdate, user: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "Not found")
    if u.id == user.id and (body.role != "admin" or not body.active):
        raise HTTPException(400, "You cannot demote or disable yourself")
    hospital_id = body.hospital_id if body.hospital_id is not None else u.hospital_id
    insurer = (body.insurer if body.insurer is not None else u.insurer or "").strip() or None
    if body.role == "staff" and not (hospital_id and db.get(Hospital, hospital_id)):
        raise HTTPException(422, "Choose the hospital this desk user works for")
    if body.role == "insurer" and not insurer:
        raise HTTPException(422, "Choose the insurance company this claims officer works for")
    u.role, u.active = body.role, body.active
    u.hospital_id = hospital_id if body.role == "staff" else None
    u.insurer = insurer if body.role == "insurer" else None
    db.commit()
    return u


@router.get("/admin/organisations")
def organisations(user: User = Depends(admin), db: Session = Depends(get_db)):
    """Hospitals and insurance companies an admin can assign to desk users and claims officers."""
    hospitals = db.scalars(select(Hospital).order_by(Hospital.name)).all()
    names = {n for h in hospitals for n in (h.networks or [])}
    names |= {p for p in db.scalars(select(Policy.insurer)) if p}
    names |= {u for u in db.scalars(select(User.insurer)) if u}
    return {"hospitals": [{"id": h.id, "name": h.name} for h in hospitals], "insurers": sorted(names)}


@router.get("/admin/audit")
def audit(limit: int = 100, user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 500))).all()
    return [
        {
            "id": a.id,
            "ts": a.ts,
            "user": a.user_email,
            "method": a.method,
            "path": a.path,
            "status": a.status,
            "ms": a.duration_ms,
            "ip": a.ip,
            "action": a.action,
        }
        for a in rows
    ]


@router.get("/admin/llm")
def llm_info(user: User = Depends(admin)):
    """Claude usage per step: successes, validator rejections, failures and the last error."""
    s = get_settings()
    return {"enabled": s.use_llm, "model": s.llm_model, "steps": llm_status.snapshot()}


@router.get("/admin/ranker")
def ranker_info(user: User = Depends(staff)):
    return {"kind": ranker.kind, "meta": ranker.meta, "importance": ranker.importance(), "features": FEATURES}


@router.post("/admin/ranker/retrain")
def retrain(user: User = Depends(admin), db: Session = Depends(get_db)):
    if ranker.kind != "lightgbm":
        raise HTTPException(409, "LightGBM is not available on this server")
    rows = []
    for fb in db.scalars(select(Feedback)).all():
        rec = db.get(Recommendation, fb.recommendation_id)
        item = next((x for x in rec.results if x["id"] == fb.hospital_id), None) if rec else None
        if item:
            rows.append(([item["features"][f] for f in FEATURES], 3 if fb.helpful else 0, rec.id))
    return ranker.train(rows)
