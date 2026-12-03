"""Cashless claim workflow: states, who may move a claim between them, and service levels.

The flow follows how cashless hospitalisation works in India:

    patient intimates a planned admission            -> intimated
    hospital insurance (TPA) desk sends pre-auth     -> preauth_submitted
    insurer approves / asks a query / rejects        -> approved | query | rejected
    hospital answers a query                         -> preauth_submitted
    hospital sends the final bill at discharge       -> final_submitted
    insurer settles the final bill                   -> settled

Service levels come from the IRDAI Master Circular on Health Insurance Business
(29 May 2024): a cashless request must be decided within one hour, and final
authorisation at discharge given within three hours.

Pure Python, no I/O, so the whole state machine is unit-tested.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.engine.money import inr

INTIMATED = "intimated"
PREAUTH_SUBMITTED = "preauth_submitted"
QUERY = "query"
APPROVED = "approved"
REJECTED = "rejected"
FINAL_SUBMITTED = "final_submitted"
SETTLED = "settled"
CANCELLED = "cancelled"

STATUS_LABEL = {
    INTIMATED: "Intimated",
    PREAUTH_SUBMITTED: "Pre-auth submitted",
    QUERY: "Query raised",
    APPROVED: "Pre-auth approved",
    REJECTED: "Rejected",
    FINAL_SUBMITTED: "Final bill submitted",
    SETTLED: "Settled",
    CANCELLED: "Cancelled",
}
OPEN = {INTIMATED, PREAUTH_SUBMITTED, QUERY, APPROVED, FINAL_SUBMITTED}

PREAUTH_SLA_MIN = 60  # IRDAI: decide a cashless request within 1 hour
DISCHARGE_SLA_MIN = 180  # IRDAI: final authorisation within 3 hours

INSURER = ("insurer", "admin")
HOSPITAL = ("staff", "admin")

# Documents the hospital desk must confirm before sending a pre-authorisation.
REQUIRED_DOCS = [
    "Health card or policy copy",
    "Patient photo ID",
    "Doctor's advice with diagnosis and planned procedure",
    "Investigation reports",
    "Signed pre-authorisation form",
]
OPTIONAL_DOCS = ["KYC of policyholder", "Past records for pre-existing condition"]


@dataclass(frozen=True)
class Transition:
    to: str
    roles: tuple[str, ...]
    needs_note: bool = False
    needs_amount: bool = False
    label: str = ""


TRANSITIONS: dict[tuple[str, str], Transition] = {
    (INTIMATED, "submit"): Transition(PREAUTH_SUBMITTED, HOSPITAL, label="Send pre-authorisation"),
    (QUERY, "respond"): Transition(PREAUTH_SUBMITTED, HOSPITAL, needs_note=True, label="Answer query"),
    (PREAUTH_SUBMITTED, "approve"): Transition(APPROVED, INSURER, needs_amount=True, label="Approve"),
    (PREAUTH_SUBMITTED, "query"): Transition(QUERY, INSURER, needs_note=True, label="Raise query"),
    (PREAUTH_SUBMITTED, "reject"): Transition(REJECTED, INSURER, needs_note=True, label="Reject"),
    (APPROVED, "discharge"): Transition(FINAL_SUBMITTED, HOSPITAL, needs_amount=True, label="Submit final bill"),
    (FINAL_SUBMITTED, "settle"): Transition(SETTLED, INSURER, needs_amount=True, label="Settle"),
    (INTIMATED, "cancel"): Transition(CANCELLED, ("patient", "admin"), label="Cancel claim"),
    (PREAUTH_SUBMITTED, "cancel"): Transition(CANCELLED, ("patient", "admin"), label="Cancel claim"),
    (QUERY, "cancel"): Transition(CANCELLED, ("patient", "admin"), label="Cancel claim"),
}


class ClaimError(ValueError):
    """An action that is not allowed; the message is shown to the user."""


def allowed_actions(status: str, role: str) -> list[dict]:
    return [
        {"action": a, "label": t.label, "needs_note": t.needs_note, "needs_amount": t.needs_amount}
        for (s, a), t in TRANSITIONS.items()
        if s == status and role in t.roles
    ]


def apply(
    status: str,
    action: str,
    role: str,
    *,
    note: str = "",
    amount: float | None = None,
    limit: float | None = None,
    documents: list[str] | None = None,
) -> str:
    """Validate an action and return the new status. `limit` caps approved and settled amounts."""
    t = TRANSITIONS.get((status, action))
    if t is None:
        raise ClaimError(f"Cannot {action} a claim that is {STATUS_LABEL.get(status, status).lower()}")
    if role not in t.roles:
        raise ClaimError(f"Only {' or '.join(t.roles)} users can {action} this claim")
    if t.needs_note and not note.strip():
        raise ClaimError("A note is required for this action")
    if t.needs_amount:
        if amount is None or amount <= 0:
            raise ClaimError("Enter an amount greater than zero")
        if limit is not None and action in ("approve", "settle") and amount > limit + 0.5:
            raise ClaimError(f"Amount exceeds the payable limit of {inr(limit)}")
    if action == "submit":
        missing = [d for d in REQUIRED_DOCS if d not in (documents or [])]
        if missing:
            raise ClaimError("Confirm these documents first: " + "; ".join(missing))
    return t.to


@dataclass
class Sla:
    stage: str
    limit_min: int
    started: datetime
    ended: datetime | None

    def minutes(self, now: datetime) -> float:
        return ((self.ended or now) - self.started).total_seconds() / 60

    def as_dict(self, now: datetime) -> dict:
        m = self.minutes(now)
        return {
            "stage": self.stage,
            "limit_min": self.limit_min,
            "started": self.started.isoformat(),
            "ended": self.ended.isoformat() if self.ended else None,
            "minutes": round(m, 1),
            "running": self.ended is None,
            "met": m <= self.limit_min,
        }


def slas(events: list[tuple[str, datetime]]) -> list[Sla]:
    """Insurer turnaround for each decision stage, from (status, time) events in order.

    Each pre-auth submission (including a resubmission after a query) starts a
    one-hour clock that the insurer's next decision stops; a final bill starts a
    three-hour clock that settlement stops."""
    out: list[Sla] = []
    prev = None
    for status, ts in events:
        if status == prev:  # an event that did not change the status (e.g. a document upload)
            continue
        prev = status
        if status == CANCELLED and out and out[-1].ended is None:
            out.pop()  # withdrawn before the insurer decided: no decision to time
            continue
        if out and out[-1].ended is None and status != out[-1].stage:
            out[-1].ended = ts
        if status == PREAUTH_SUBMITTED:
            out.append(Sla(PREAUTH_SUBMITTED, PREAUTH_SLA_MIN, ts, None))
        elif status == FINAL_SUBMITTED:
            out.append(Sla(FINAL_SUBMITTED, DISCHARGE_SLA_MIN, ts, None))
    return out
