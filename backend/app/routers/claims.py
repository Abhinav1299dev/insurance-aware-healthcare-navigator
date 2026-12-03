from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.engine import claims as C
from app.models import Claim, ClaimEvent, Hospital, Policy, Recommendation, User
from app.security import current_user, require_role
from app.services import claims as svc

router = APIRouter(prefix="/api/claims", tags=["claims"])
desk_or_insurer = require_role("staff", "insurer", "admin")


class ClaimIn(BaseModel):
    recommendation_id: int
    hospital_id: str = Field(max_length=20)


class ActionIn(BaseModel):
    action: str = Field(max_length=20)
    note: str = Field("", max_length=2000)
    amount: float | None = Field(None, ge=0, le=100_000_000)


class DocumentsIn(BaseModel):
    documents: list[str] = Field(default_factory=list, max_length=20)


def _get(db: Session, cid: int, user: User) -> Claim:
    c = db.get(Claim, cid)
    if not c or not svc.can_see(db, c, user):
        raise HTTPException(404, "Claim not found")
    return c


def _event(c: Claim, user: User | None, action: str, note: str = "", amount: float | None = None) -> None:
    c.events.append(
        ClaimEvent(
            actor_id=user.id if user else None,
            actor_name=user.name if user else "System",
            actor_role=user.role if user else "system",
            action=action,
            status=c.status,
            note=note,
            amount=amount,
        )
    )
    c.updated_at = svc.utcnow()


@router.post("", status_code=201)
def intimate(body: ClaimIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Patient intimates a planned cashless admission from one of their recommendations."""
    r = db.get(Recommendation, body.recommendation_id)
    if not r or r.user_id != user.id:
        raise HTTPException(404, "Recommendation not found")
    item = next((x for x in r.results if x["id"] == body.hospital_id), None)
    if not item:
        raise HTTPException(400, "Hospital not in this recommendation")
    if not item.get("cashless"):
        raise HTTPException(
            400, "This hospital is outside your insurer's network: claim by reimbursement after discharge"
        )
    dup = db.scalar(
        select(Claim).where(
            Claim.recommendation_id == r.id, Claim.hospital_id == body.hospital_id, Claim.status.in_(C.OPEN)
        )
    )
    if dup:
        raise HTTPException(409, f"Claim {dup.number} is already open for this admission")
    p = db.get(Policy, r.policy_id)
    h = db.get(Hospital, body.hospital_id)
    if p is None or h is None:
        raise HTTPException(404, "Policy or hospital not found")
    c = Claim(
        number="pending",
        user_id=user.id,
        policy_id=p.id,
        recommendation_id=r.id,
        hospital_id=h.id,
        hospital_name=h.name,
        insurer=p.insurer or "",
        procedure=r.request["procedure"],
        request=r.request,
        estimate=item["cost"],
        status=C.INTIMATED,
        documents=[],
    )
    db.add(c)
    db.flush()
    c.number = f"CL-{c.created_at.year}-{c.id:05d}"
    _event(c, user, "intimate", f"Planned admission on {r.request['admission']} at {h.name}", item["cost"]["claim"])
    db.commit()
    return svc.view(db, c, user)


@router.get("")
def list_claims(status: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = svc.visible(select(Claim), user).order_by(Claim.updated_at.desc()).limit(200)
    if status == "open":
        q = q.where(Claim.status.in_(C.OPEN))
    elif status:
        q = q.where(Claim.status == status)
    return [svc.summary(c) for c in db.scalars(q)]


@router.get("/stats")
def claim_stats(user: User = Depends(desk_or_insurer), db: Session = Depends(get_db)):
    return svc.stats(list(db.scalars(svc.visible(select(Claim), user))))


@router.get("/{cid}")
def get_claim(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return svc.view(db, _get(db, cid, user), user)


@router.put("/{cid}/documents")
def set_documents(cid: int, body: DocumentsIn, user: User = Depends(desk_or_insurer), db: Session = Depends(get_db)):
    """Hospital desk confirms which documents it holds before sending the pre-authorisation."""
    c = _get(db, cid, user)
    if user.role == "insurer":
        raise HTTPException(403, "Documents are confirmed by the hospital desk")
    if c.status not in (C.INTIMATED, C.QUERY):
        raise HTTPException(409, "Documents can only change before the pre-authorisation is sent")
    known = set(C.REQUIRED_DOCS) | set(C.OPTIONAL_DOCS)
    c.documents = [d for d in body.documents if d in known]
    c.updated_at = svc.utcnow()
    db.commit()
    return svc.view(db, c, user)


@router.post("/{cid}/actions")
def act(cid: int, body: ActionIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _get(db, cid, user)
    if user.role == "patient" and c.user_id != user.id:
        raise HTTPException(404, "Claim not found")
    limit = None
    if body.action == "approve":
        limit = svc.assess(db, c).get("payable")
    elif body.action == "settle":
        limit = svc.assess(db, c, c.final_bill).get("payable")
    try:
        c.status = C.apply(
            c.status, body.action, user.role, note=body.note, amount=body.amount, limit=limit, documents=c.documents
        )
    except C.ClaimError as e:
        raise HTTPException(409, str(e)) from e
    if body.action == "approve":
        c.approved_amount = body.amount
    elif body.action == "discharge":
        c.final_bill = body.amount
    elif body.action == "settle":
        c.settled_amount = body.amount
    _event(c, user, body.action, body.note.strip(), body.amount)
    db.commit()
    return svc.view(db, c, user)
