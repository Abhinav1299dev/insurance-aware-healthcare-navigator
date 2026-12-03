"""In-app notifications (the bell in the top bar) and the public e-health card check."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Notification, Policy, User
from app.security import current_user
from app.services import ecard
from app.services.claims import aware

router = APIRouter(tags=["notifications"])


class ReadIn(BaseModel):
    ids: list[int] | None = Field(None, max_length=200)  # None marks everything read


@router.get("/api/notifications")
def list_notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(30)
    ).all()
    unread = db.scalar(
        select(func.count()).select_from(Notification).where(Notification.user_id == user.id, ~Notification.read)
    )
    return {
        "unread": unread or 0,
        "items": [
            {
                "id": n.id,
                "title": n.title,
                "body": n.body,
                "link": n.link,
                "kind": n.kind,
                "read": n.read,
                "created_at": aware(n.created_at).isoformat(),
            }
            for n in rows
        ],
    }


@router.post("/api/notifications/read")
def mark_read(body: ReadIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = update(Notification).where(Notification.user_id == user.id, ~Notification.read)
    if body.ids is not None:
        q = q.where(Notification.id.in_(body.ids))
    db.execute(q.values(read=True))
    db.commit()
    return {"ok": True}


@router.get("/api/verify/{tok}")
def verify_card(tok: str, db: Session = Depends(get_db)):
    """Public: a hospital desk scans the card's QR code and sees whether the cover is genuine."""
    pid = ecard.parse(tok[:40])
    p = db.get(Policy, pid) if pid else None
    if p is None:
        raise HTTPException(404, "This card could not be verified")
    return {"valid": True, **ecard.card(p, db.get(User, p.owner_id), public=True)}
