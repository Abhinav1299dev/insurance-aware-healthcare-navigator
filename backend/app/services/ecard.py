"""E-health card: a signed card number a hospital desk can verify by scanning a QR code.

The QR holds only a token: the policy id and an HMAC of it under the server secret. Anyone with the token
can see the minimal facts a hospital needs (insurer, cover, holder's first name); nothing else is exposed,
and a forged or edited token fails the signature check.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import date

from app.config import get_settings
from app.engine.planner import cover_timeline
from app.models import Policy, User
from app.services.recommend import coverage_from_policy


def _sig(pid: int) -> str:
    key = get_settings().jwt_secret.encode()
    return hmac.new(key, f"ecard:{pid}".encode(), hashlib.sha256).hexdigest()[:20]


def token(pid: int) -> str:
    return f"{pid}-{_sig(pid)}"


def parse(tok: str) -> int | None:
    """Policy id if the token's signature is valid, else None."""
    m = re.fullmatch(r"([0-9]{1,9})-([0-9a-f]{20})", tok)
    if not m:
        return None
    pid = int(m.group(1))
    return pid if hmac.compare_digest(m.group(2), _sig(pid)) else None


def card_number(p: Policy) -> str:
    prefix = "".join(w[0] for w in (p.insurer or "Health Cover").split()[:3]).upper()
    return f"{prefix}-{p.id:06d}-{_sig(p.id)[:4].upper()}"


def masked(name: str) -> str:
    """First name and initials only: enough for a desk to match the patient's photo ID."""
    parts = (name or "").split()
    if not parts:
        return ""
    return " ".join([parts[0]] + [f"{w[0]}." for w in parts[1:]])


def card(p: Policy, owner: User | None, *, public: bool = False) -> dict:
    cov = coverage_from_policy(p, [])
    t = cover_timeline(cov, date.today())
    v = p.coverage or {}
    holder = owner.name if owner else ""
    return {
        "token": token(p.id),
        "card_number": card_number(p),
        "holder": masked(holder) if public else holder,
        "insurer": p.insurer or v.get("insurer") or "",
        "plan": p.name,
        "sum_insured": cov.sum_insured,
        "room_limit": round(cov.room_limit) if cov.room_rent_pct < 1 else None,
        "copay_pct": cov.copay_pct,
        "policy_start": cov.policy_start.isoformat(),
        "covered_now": t["counts"].get("covered", 0),
        "waiting": t["counts"].get("waiting", 0),
        "status": "active" if p.status == "processed" else "pending",
        "verified_on": date.today().isoformat(),
    }
