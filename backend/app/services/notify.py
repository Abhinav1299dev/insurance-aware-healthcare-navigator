"""In-app notifications: who hears about each claim event.

The patient hears about every step of their own claim; the hospital desk about
claims at its hospital that need it; the insurer's claims officers about claims
waiting for their decision. Admins are not notified (they see everything)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.catalog import label
from app.engine.money import inr, same_insurer
from app.models import Claim, Notification, User


def _inr(x: float | None) -> str:
    return "" if x is None else inr(x)


def desk_users(db: Session, claim: Claim) -> list[User]:
    q = select(User).where(User.role == "staff", User.active, User.hospital_id == claim.hospital_id)
    return list(db.scalars(q))


def insurer_users(db: Session, claim: Claim) -> list[User]:
    users = db.scalars(select(User).where(User.role == "insurer", User.active)).all()
    return [u for u in users if same_insurer(u.insurer, claim.insurer)]


def _send(db: Session, users: list[User], title: str, body: str, link: str, kind: str) -> None:
    for u in users:
        db.add(Notification(user_id=u.id, title=title, body=body, link=link, kind=kind))


# action -> list of (audience, kind, title template, body template)
MESSAGES: dict[str, list[tuple[str, str, str, str]]] = {
    "intimate": [
        (
            "patient",
            "success",
            "Claim {number} started",
            "The insurance desk at {hospital} has been told about your admission.",
        ),
        (
            "desk",
            "action",
            "New cashless intimation {number}",
            "{patient}: {procedure}, admission {admission}. Check documents and send the pre-authorisation.",
        ),
    ],
    "submit": [
        (
            "patient",
            "info",
            "Pre-authorisation sent for {number}",
            "{hospital} sent your request to {insurer}. A decision is due within 1 hour.",
        ),
        (
            "insurer",
            "action",
            "Decide {number} within 1 hour",
            "{hospital}: {procedure} for {patient}. Estimated payable {estimate}.",
        ),
    ],
    "respond": [
        ("insurer", "action", "Query answered on {number}", "{hospital} replied: {note}"),
    ],
    "query": [
        ("desk", "action", "Insurer query on {number}", "{note}"),
        ("patient", "warning", "The insurer needs more information on {number}", "{note}"),
    ],
    "approve": [
        ("patient", "success", "Cashless approved: {amount}", "Claim {number} at {hospital} is pre-authorised."),
        ("desk", "success", "{number} approved for {amount}", "{patient} can be admitted on cashless terms."),
    ],
    "reject": [
        ("patient", "warning", "Claim {number} was not approved", "{note}"),
        ("desk", "info", "{number} rejected", "{note}"),
    ],
    "discharge": [
        (
            "insurer",
            "action",
            "Final bill on {number}: settle within 3 hours",
            "{hospital} submitted a final bill of {amount}.",
        ),
        (
            "patient",
            "info",
            "Final bill submitted for {number}",
            "{hospital} sent a final bill of {amount} to {insurer}.",
        ),
    ],
    "settle": [
        ("patient", "success", "Claim {number} settled", "{insurer} paid {amount} to {hospital}. Your share: {share}."),
        ("desk", "success", "{number} settled for {amount}", "Payment from {insurer}."),
    ],
    "cancel": [
        ("desk", "info", "{number} cancelled", "Cancelled by {actor}. No admission is needed for this claim."),
        ("insurer", "info", "{number} cancelled", "Cancelled by {actor} before a decision was needed."),
        ("patient", "info", "{number} cancelled", "Cancelled by {actor}."),
    ],
    "document": [
        ("desk", "info", "New document on {number}", "{actor} uploaded {note}"),
        ("patient", "info", "New document on {number}", "{actor} uploaded {note}"),
    ],
}


def claim_event(
    db: Session, claim: Claim, action: str, actor: User, note: str = "", amount: float | None = None
) -> None:
    patient = db.get(User, claim.user_id)
    share = None
    if action == "settle" and claim.final_bill is not None and amount is not None:
        share = claim.final_bill - amount

    ctx = {
        "number": claim.number,
        "hospital": claim.hospital_name,
        "insurer": claim.insurer,
        "patient": patient.name if patient else "Patient",
        "procedure": label(claim.procedure).lower(),
        "admission": claim.request.get("admission", ""),
        "note": note or "No note",
        "actor": actor.name,
        "amount": _inr(amount),
        "share": _inr(share),
        "estimate": _inr((claim.estimate or {}).get("claim")),
    }
    audiences = {
        "patient": [patient] if patient else [],
        "desk": desk_users(db, claim),
        "insurer": insurer_users(db, claim),
    }
    for audience, kind, title, body in MESSAGES.get(action, []):
        users = [u for u in audiences[audience] if u.id != actor.id]
        _send(db, users, title.format(**ctx), body.format(**ctx), f"/claims/{claim.id}", kind)
