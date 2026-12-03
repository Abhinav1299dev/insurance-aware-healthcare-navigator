"""Claims service: visibility, the claims-officer assessment and the view sent to the UI.

The assessment re-runs the same deterministic rules and cost estimator that
produced the recommendation, at the claim's admission date (or on the final
bill at discharge). It recommends, it does not decide: the claims officer
approves, queries or rejects, and any amount above the payable limit is refused.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Select, false, func, select
from sqlalchemy.orm import Session

from app.engine import claims as C
from app.engine import decision as D
from app.engine.catalog import label
from app.engine.money import inr
from app.models import Claim, ClaimDocument, Hospital, Policy, User
from app.services.recommend import (
    AREAS,
    coverage_from_policy,
    engine_hospital,
    haversine,
    in_network,
    requirement,
)


def utcnow() -> datetime:
    return datetime.now(UTC)


def aware(ts: datetime) -> datetime:
    """SQLite returns naive datetimes; all stored times are UTC."""
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def visible(q: Select, user: User) -> Select:
    """Patients see their own claims, a hospital desk its hospital's, an insurer its company's."""
    if user.role == "patient":
        return q.where(Claim.user_id == user.id)
    if user.role == "staff":  # a desk without a hospital sees nothing
        return q.where(Claim.hospital_id == user.hospital_id) if user.hospital_id else q.where(false())
    if user.role == "insurer":  # exact company only (case ignored)
        if not user.insurer:
            return q.where(false())
        return q.where(func.lower(func.trim(Claim.insurer)) == user.insurer.strip().lower())
    if user.role == "admin":
        return q
    return q.where(false())


def committed_elsewhere(db: Session, claim: Claim) -> float:
    """Sum insured already promised to this policy's other claims (approved, billed or settled)."""
    others = db.scalars(
        select(Claim).where(
            Claim.policy_id == claim.policy_id,
            Claim.id != claim.id,
            Claim.status.in_((C.APPROVED, C.FINAL_SUBMITTED, C.SETTLED)),
        )
    )
    return float(sum((o.settled_amount if o.status == C.SETTLED else o.approved_amount) or 0 for o in others))


def can_see(db: Session, claim: Claim, user: User) -> bool:
    return db.scalar(visible(select(Claim.id).where(Claim.id == claim.id), user)) is not None


def _flag(level: str, text: str, clause: str | None = None) -> dict:
    return {"level": level, "text": text, "clause": clause}


def assess(db: Session, claim: Claim, bill: float | None = None) -> dict:
    """Rules and payable amount for this claim today; `bill` assesses the final bill instead of the estimate."""
    p = db.get(Policy, claim.policy_id)
    h = db.get(Hospital, claim.hospital_id)
    if p is None or h is None or claim.procedure not in (h.packages or {}):
        return {"available": False, "reason": "Policy or hospital package no longer available"}
    hospitals = list(db.scalars(select(Hospital)))
    cov = coverage_from_policy(p, hospitals)
    used_elsewhere = committed_elsewhere(db, claim)
    cov.si_used = int(cov.si_used + used_elsewhere)
    req = claim.request
    r = requirement(req)
    origin = AREAS.get(req.get("area") or "Kothrud", AREAS["Kothrud"])
    eh = engine_hospital(h, claim.procedure, req.get("room_category") or "twin", 0.0, bill)
    eh.distance_km = round(haversine(origin, (h.lat, h.lon)), 1)
    rules = D.check_eligibility(r, cov, eh)
    est = D.estimate_oop(r, cov, eh)
    cm = (p.confidence or {}).get("_clause_map", {})

    flags = [_flag("block", x.reason[:1].upper() + x.reason[1:], x.clause_id) for x in rules if not x.passed]
    if est.proration_factor < 1:
        flags.append(
            _flag(
                "warn",
                f"Room rent {inr(eh.room_rent)}/day is above the limit of {inr(cov.room_limit)}: "
                f"room-linked charges paid at {est.proration_factor:.0%}",
                cm.get("room"),
            )
        )
    if est.after_sub_limit < est.after_proration - 0.5:
        flags.append(
            _flag(
                "info",
                f"Procedure sub-limit caps the admissible amount at {inr(est.after_sub_limit)}",
                cm.get("sublimit"),
            )
        )
    if est.after_deductible < est.after_sub_limit - 0.5:
        flags.append(_flag("info", f"Deductible of {inr(cov.deductible)} applied", cm.get("deductible")))
    if used_elsewhere:
        flags.append(
            _flag(
                "info", f"{inr(used_elsewhere)} of the sum insured is already committed to other claims", cm.get("si")
            )
        )
    if est.copay_applied:
        flags.append(_flag("info", f"Co-payment of {est.copay_applied:.0%} applies at age {r.age}", cm.get("copay")))
    shown = (claim.estimate or {}).get("claim")
    if bill is None and shown is not None and abs(shown - est.claim) > 0.5:
        flags.append(
            _flag("warn", f"Payable amount changed since intimation (was {inr(shown)}); policy or tariff updated")
        )
    blocked = any(f["level"] == "block" for f in flags)
    return {
        "available": True,
        "basis": "final bill" if bill is not None else "pre-authorisation estimate",
        "verdict": D.verdict(rules),
        "cashless": in_network(h, p.insurer or ""),
        "rules": [
            {"rule": x.rule, "passed": x.passed, "reason": x.reason, "clause": x.clause_id, "blocking": x.blocking}
            for x in rules
        ],
        "cost": {
            "bill": est.bill,
            "after_proration": round(est.after_proration, 2),
            "after_sub_limit": round(est.after_sub_limit, 2),
            "after_deductible": round(est.after_deductible, 2),
            "claim": est.claim,
            "oop": est.oop,
            "proration_factor": round(est.proration_factor, 4),
            "copay_applied": est.copay_applied,
        },
        "payable": 0.0 if blocked else est.claim,
        "recommendation": "reject" if blocked else "approve",
        "flags": flags,
    }


def view(db: Session, claim: Claim, user: User, *, with_assessment: bool = True) -> dict:
    now = utcnow()
    events = [(e.status, aware(e.ts)) for e in claim.events]
    own = user.role == "patient" and claim.user_id == user.id
    acts = C.allowed_actions(claim.status, user.role) if (user.role != "patient" or own) else []
    patient = db.get(User, claim.user_id)
    out = {
        "id": claim.id,
        "number": claim.number,
        "status": claim.status,
        "status_label": C.STATUS_LABEL.get(claim.status, claim.status),
        "open": claim.status in C.OPEN,
        "procedure": claim.procedure,
        "procedure_label": label(claim.procedure),
        "hospital_id": claim.hospital_id,
        "hospital_name": claim.hospital_name,
        "insurer": claim.insurer,
        "policy_id": claim.policy_id,
        "recommendation_id": claim.recommendation_id,
        "patient": {"name": patient.name if patient else "", "age": claim.request.get("age")},
        "request": claim.request,
        "estimate": claim.estimate,
        "documents": claim.documents or [],
        "files": [
            {
                "id": d.id,
                "kind": d.kind,
                "filename": d.filename,
                "content_type": d.content_type,
                "size": d.size,
                "uploaded_by": d.uploaded_by,
                "uploaded_role": d.uploaded_role,
                "created_at": aware(d.created_at).isoformat(),
            }
            for d in db.scalars(
                select(ClaimDocument).where(ClaimDocument.claim_id == claim.id).order_by(ClaimDocument.id)
            )
        ],
        "required_documents": C.REQUIRED_DOCS,
        "optional_documents": C.OPTIONAL_DOCS,
        "approved_amount": claim.approved_amount,
        "final_bill": claim.final_bill,
        "settled_amount": claim.settled_amount,
        "created_at": aware(claim.created_at).isoformat(),
        "updated_at": aware(claim.updated_at).isoformat(),
        "actions": acts,
        "sla": [s.as_dict(now) for s in C.slas(events)],
        "events": [
            {
                "ts": aware(e.ts).isoformat(),
                "actor": e.actor_name,
                "role": e.actor_role,
                "action": e.action,
                "status": e.status,
                "status_label": C.STATUS_LABEL.get(e.status, e.status),
                "note": e.note,
                "amount": e.amount,
            }
            for e in claim.events
        ],
    }
    if with_assessment:
        bill = claim.final_bill if claim.status in (C.FINAL_SUBMITTED, C.SETTLED) else None
        out["assessment"] = assess(db, claim, bill)
    return out


def summary(claim: Claim) -> dict:
    sla = C.slas([(e.status, aware(e.ts)) for e in claim.events])
    running = next((s.as_dict(utcnow()) for s in sla if s.ended is None), None)
    return {
        "id": claim.id,
        "number": claim.number,
        "status": claim.status,
        "status_label": C.STATUS_LABEL.get(claim.status, claim.status),
        "procedure_label": label(claim.procedure),
        "hospital_name": claim.hospital_name,
        "insurer": claim.insurer,
        "admission": claim.request.get("admission"),
        "estimate_claim": (claim.estimate or {}).get("claim"),
        "approved_amount": claim.approved_amount,
        "settled_amount": claim.settled_amount,
        "updated_at": aware(claim.updated_at).isoformat(),
        "sla_running": running,
    }


def stats(claims: list[Claim]) -> dict:
    now = utcnow()
    decided = [s for c in claims for s in C.slas([(e.status, aware(e.ts)) for e in c.events]) if s.ended]
    pre = [s for s in decided if s.stage == C.PREAUTH_SUBMITTED]
    by_status: dict[str, int] = {}
    for c in claims:
        by_status[c.status] = by_status.get(c.status, 0) + 1
    approved = sum(1 for c in claims if c.approved_amount is not None)
    rejected = by_status.get(C.REJECTED, 0)
    return {
        "total": len(claims),
        "open": sum(1 for c in claims if c.status in C.OPEN),
        "by_status": by_status,
        "awaiting_insurer": sum(1 for c in claims if c.status in (C.PREAUTH_SUBMITTED, C.FINAL_SUBMITTED)),
        "awaiting_hospital": sum(1 for c in claims if c.status in (C.INTIMATED, C.QUERY, C.APPROVED)),
        "avg_preauth_minutes": round(sum(s.minutes(now) for s in pre) / len(pre), 1) if pre else None,
        "sla_met_pct": round(100 * sum(1 for s in decided if s.minutes(now) <= s.limit_min) / len(decided))
        if decided
        else None,
        "approved_total": round(sum(c.approved_amount or 0 for c in claims), 2),
        "settled_total": round(sum(c.settled_amount or 0 for c in claims), 2),
        "approval_rate": round(100 * approved / (approved + rejected)) if approved + rejected else None,
    }


def breakdown(claims: list[Claim], key) -> list[dict]:
    """The same KPIs per counterparty (insurer for a hospital desk, hospital for an insurer), busiest first."""
    groups: dict[str, list[Claim]] = {}
    for c in claims:
        groups.setdefault(key(c), []).append(c)
    keep = ("total", "open", "avg_preauth_minutes", "sla_met_pct", "approved_total", "settled_total", "approval_rate")
    rows = [{"name": k, **{f: v for f, v in stats(g).items() if f in keep}} for k, g in groups.items()]
    return sorted(rows, key=lambda r: (-r["total"], r["name"]))
