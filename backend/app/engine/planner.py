"""Patient planning helpers built on the decision core.

Two questions patients ask before they book a hospital:

* "When will my policy cover this treatment?"  ->  `cover_timeline`
* "How much would I save in a cheaper room?"   ->  `room_options`

Both reuse the deterministic rules and the cost estimator in `decision.py`, so
the answers here always match what the recommendation shows.
"""

from __future__ import annotations

import calendar
from dataclasses import replace
from datetime import date, timedelta

from app.engine import decision as D
from app.engine.catalog import PROCEDURES, ROOM_CATEGORIES


def add_months(d: date, months: int) -> date:
    """First date on which `months` full months have passed since `d`, as `months_between` counts them.

    Normally the same day of the month. When that day does not exist (31 Jan + 1
    month) the month is not yet complete on 28 Feb, so the answer is 1 March."""
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    last = calendar.monthrange(year, month)[1]
    if d.day <= last:
        return date(year, month, d.day)
    return date(year, month, last) + timedelta(days=1)


def covered_from(cov: D.Coverage, procedure: str) -> date:
    """First admission date that passes both the initial and the procedure waiting period."""
    start = cov.policy_start + timedelta(days=cov.initial_wait_days)
    need = cov.specific_waits.get(procedure)
    if need is not None:
        start = max(start, add_months(cov.policy_start, need))
    return start


def cover_timeline(cov: D.Coverage, today: date) -> dict:
    """For every procedure in the catalogue: covered now, covered from a date, or excluded.

    Consistent with `check_eligibility`: an admission on `covered_from` passes
    the waiting-period rules, the day before does not (accidents skip the
    initial wait, which is noted separately)."""
    items = []
    c = cov.clauses
    for pid, meta in PROCEDURES.items():
        sub_limit = cov.sub_limits.get(pid)
        if pid in cov.exclusions:
            items.append(
                {
                    "procedure": pid,
                    "label": meta["label"],
                    "status": "excluded",
                    "covered_from": None,
                    "days_left": None,
                    "clause": c.get("exclusion"),
                    "sub_limit": sub_limit,
                }
            )
            continue
        when = covered_from(cov, pid)
        specific = pid in cov.specific_waits
        items.append(
            {
                "procedure": pid,
                "label": meta["label"],
                "status": "covered" if today >= when else "waiting",
                "covered_from": when.isoformat(),
                "days_left": max(0, (when - today).days),
                "wait_months": cov.specific_waits.get(pid),
                "clause": c.get("specific") if specific else c.get("initial"),
                "sub_limit": sub_limit,
            }
        )
    order = {"waiting": 0, "covered": 1, "excluded": 2}
    items.sort(key=lambda x: (order[x["status"]], x["days_left"] or 0, x["label"]))
    return {
        "today": today.isoformat(),
        "policy_start": cov.policy_start.isoformat(),
        "initial_wait_days": cov.initial_wait_days,
        "ped_wait_months": cov.ped_wait_months,
        "ped_covered_from": add_months(cov.policy_start, cov.ped_wait_months).isoformat(),
        "counts": {k: sum(1 for x in items if x["status"] == k) for k in order},
        "items": items,
    }


def room_options(req: D.Requirement, cov: D.Coverage, h: D.Hospital, rooms: dict[str, int]) -> list[dict]:
    """Out-of-pocket cost at this hospital for each room category it offers."""
    out = []
    for cat, rent in sorted(rooms.items(), key=lambda kv: kv[1]):
        est = D.estimate_oop(req, cov, replace(h, room_rent=int(rent)))
        out.append(
            {
                "category": cat,
                "label": ROOM_CATEGORIES.get(cat, cat),
                "rent": int(rent),
                "within_limit": rent <= cov.room_limit,
                "oop": round(est.oop, 2),
                "claim": round(est.claim, 2),
            }
        )
    return out
