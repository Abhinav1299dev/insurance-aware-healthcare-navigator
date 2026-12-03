from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.engine.planner import cover_timeline
from app.models import Claim, Feedback, Policy, Recommendation, User
from app.schemas import CoverageUpdate, PolicyDetail, PolicyOut
from app.security import current_user
from app.services import ecard, retrieval
from app.services import policies as svc
from app.services.recommend import coverage_from_policy

router = APIRouter(prefix="/api/policies", tags=["policies"])
MAX_BYTES = 20 * 1024 * 1024


def _own(db: Session, pid: int, user: User) -> Policy:
    p = db.get(Policy, pid)
    if not p or (p.owner_id != user.id and user.role not in ("staff", "admin")):
        raise HTTPException(404, "Policy not found")
    return p


@router.get("", response_model=list[PolicyOut])
def list_policies(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Policy).order_by(Policy.created_at.desc())
    if user.role in ("patient", "insurer"):  # an insurer sees claims, not patients' policy files
        q = q.where(Policy.owner_id == user.id)
    return db.scalars(q).all()


@router.post("", response_model=PolicyDetail, status_code=201)
async def upload(
    file: UploadFile = File(...),
    name: str = Form(""),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File larger than 20 MB")
    if not data.startswith(b"%PDF"):
        raise HTTPException(415, "Please upload a PDF policy document")
    p = Policy(
        owner_id=user.id,
        name=name or (file.filename or "Policy").rsplit(".", 1)[0],
        filename=file.filename or "policy.pdf",
    )
    db.add(p)
    db.commit()
    path = get_settings().upload_dir / f"policy_{p.id}.pdf"
    path.write_bytes(data)
    return svc.process(db, p, data)


@router.get("/{pid}", response_model=PolicyDetail)
def get_policy(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _own(db, pid, user)


@router.get("/{pid}/file")
def get_file(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    path = get_settings().upload_dir / f"policy_{p.id}.pdf"
    if not path.exists():
        raise HTTPException(404, "File not stored")
    return FileResponse(path, media_type="application/pdf", filename=p.filename)


@router.patch("/{pid}/coverage", response_model=PolicyDetail)
def update_coverage(pid: int, body: CoverageUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Human-in-the-loop correction: edited fields get confidence 1.0 and source 'user'."""
    p = _own(db, pid, user)
    cov, conf = dict(p.coverage or {}), dict(p.confidence or {})
    ev = dict(conf.get("_evidence", {}))
    for k, v in body.model_dump(exclude_unset=True).items():
        cov[k] = v.isoformat() if hasattr(v, "isoformat") else v
        conf[k] = 1.0
        ev[k] = "user"
    conf["_evidence"] = ev
    p.coverage, p.confidence = cov, conf
    if body.insurer:
        p.insurer = body.insurer
    db.commit()
    db.refresh(p)
    return p


@router.post("/{pid}/reprocess", response_model=PolicyDetail)
def reprocess(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    path = get_settings().upload_dir / f"policy_{p.id}.pdf"
    if not path.exists():
        raise HTTPException(404, "Original file not stored")
    return svc.process(db, p, path.read_bytes())


@router.delete("/{pid}", status_code=204)
def delete(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _own(db, pid, user)
    n = db.scalar(select(func.count()).select_from(Claim).where(Claim.policy_id == p.id))
    if n:
        raise HTTPException(409, f"This policy has {n} claim{'s' if n > 1 else ''} on record and cannot be deleted")
    # Remove dependent rows explicitly as well as via ON DELETE CASCADE: databases created
    # before the migrations were added have foreign keys without the cascade.
    rec_ids = select(Recommendation.id).where(Recommendation.policy_id == p.id)
    db.execute(sa_delete(Feedback).where(Feedback.recommendation_id.in_(rec_ids)))
    db.execute(sa_delete(Recommendation).where(Recommendation.policy_id == p.id))
    db.delete(p)
    db.commit()
    (get_settings().upload_dir / f"policy_{p.id}.pdf").unlink(missing_ok=True)


@router.get("/{pid}/search")
def search(pid: int, q: str, k: int = 4, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Ask-your-policy: hybrid (BM25 + dense, RRF) clause search."""
    p = _own(db, pid, user)
    idx = retrieval.index_for(p)
    return {"query": q, "backend": f"bm25+{idx.dense_name}, rrf k=60", "results": idx.search(q, max(1, min(k, 10)))}


@router.get("/{pid}/timeline")
def timeline(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """When each treatment becomes claimable under this policy (waiting periods and exclusions)."""
    p = _own(db, pid, user)
    if p.status != "processed":
        raise HTTPException(409, "Policy has not been processed")
    return cover_timeline(coverage_from_policy(p, []), date.today())


@router.get("/{pid}/card")
def health_card(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The policyholder's e-health card; its QR code links to the public verification page."""
    p = _own(db, pid, user)
    if p.status != "processed":
        raise HTTPException(409, "Policy has not been processed")
    return ecard.card(p, db.get(User, p.owner_id))
