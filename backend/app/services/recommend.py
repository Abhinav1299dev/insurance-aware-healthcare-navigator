"""M3 + M5 orchestration: policy coverage + requirement + hospitals -> ranked,
explained recommendations."""

from __future__ import annotations

import math
import time
from dataclasses import asdict
from datetime import date

import numpy as np

from app.engine import decision as D
from app.engine.catalog import PROCEDURES, ROOM_CATEGORIES, label
from app.engine.planner import room_options
from app.models import Hospital, Policy
from app.services import explain, retrieval
from app.services.ranker import FEATURES, ranker

AREAS = {
    "Kothrud": (18.5074, 73.8077),
    "Baner": (18.5590, 73.7868),
    "Aundh": (18.5580, 73.8075),
    "Shivajinagar": (18.5308, 73.8475),
    "Camp": (18.5135, 73.8770),
    "Hadapsar": (18.5089, 73.9260),
    "Viman Nagar": (18.5679, 73.9143),
    "Kharadi": (18.5515, 73.9348),
    "Wakad": (18.5987, 73.7650),
    "Hinjewadi": (18.5913, 73.7389),
    "Swargate": (18.5018, 73.8636),
    "Pimpri": (18.6298, 73.7997),
    "Katraj": (18.4575, 73.8677),
    "Deccan": (18.5167, 73.8411),
}


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    R = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def in_network(h: Hospital, insurer: str) -> bool:
    ins = insurer.lower().split(" insurance")[0].strip()
    return any(
        ins and (n.lower().startswith(ins) or ins.startswith(n.lower().split(" insurance")[0])) for n in h.networks
    )


def _int_or(value, default: int) -> int:
    """A stated 0 (e.g. "no waiting period") is kept; only a missing value takes the default."""
    return default if value is None else int(value)


def coverage_from_policy(p: Policy, hospitals: list[Hospital]) -> D.Coverage:
    v = p.coverage or {}
    cm = (p.confidence or {}).get("_clause_map", {})
    si = int(v.get("sum_insured") or 0)
    pct = v.get("room_rent_pct")
    if pct is None and v.get("room_rent_cap") and si:
        pct = v["room_rent_cap"] / si
    start = date.fromisoformat(v["policy_start"]) if v.get("policy_start") else date.today()
    return D.Coverage(
        sum_insured=si,
        room_rent_pct=float(pct if pct is not None else 1.0),
        copay_pct=float(v.get("copay_pct") or 0),
        copay_min_age=v.get("copay_min_age"),
        deductible=int(v.get("deductible") or 0),
        initial_wait_days=_int_or(v.get("initial_wait_days"), D.INITIAL_WAIT_DAYS),
        ped_wait_months=_int_or(v.get("ped_wait_months"), D.PED_WAIT_MAX_MONTHS),
        specific_waits=dict(v.get("specific_waits") or {}),
        exclusions=list(v.get("exclusions") or []),
        sub_limits=dict(v.get("sub_limits") or {}),
        network=[h.id for h in hospitals if in_network(h, p.insurer or v.get("insurer", ""))],
        policy_start=start,
        si_used=int(v.get("si_used") or 0),
        clauses={
            "initial": cm.get("initial"),
            "specific": cm.get("specific"),
            "ped": cm.get("ped"),
            "exclusion": cm.get("exclusion"),
            "network": cm.get("network"),
            "si": cm.get("si"),
        },
    )


def engine_hospital(h: Hospital, proc: str, room_cat: str, dist: float, bill: float | None = None) -> D.Hospital:
    """The decision engine's view of a hospital for one procedure and room category.

    `bill` replaces the package price, e.g. with the final bill at discharge."""
    pk = (h.packages or {})[proc]
    spec = PROCEDURES.get(proc, {"specialty": "general_surgery"})["specialty"]
    rent = (h.rooms or {}).get(room_cat) or min((h.rooms or {"x": 0}).values())
    return D.Hospital(
        h.id,
        h.name,
        int(round(bill)) if bill is not None else int(pk["package"]),
        float(pk.get("share", 0.4)),
        int(rent),
        int(pk.get("days", 3)),
        dist,
        h.nabh,
        float((h.specialties or {}).get(spec, 0.3)),
    )


def requirement(req: dict) -> D.Requirement:
    return D.Requirement(
        req["procedure"],
        date.fromisoformat(req["admission"]),
        int(req["age"]),
        declared_ped=req.get("declared_ped") or [],
        ped_related=bool(req.get("ped_related")),
        accident=bool(req.get("accident")),
        budget=int(req.get("budget") or 100000),
    )


def recommend(p: Policy, hospitals: list[Hospital], req: dict) -> dict:
    t0 = time.perf_counter()
    proc = req["procedure"]
    cov = coverage_from_policy(p, hospitals)
    cm = (p.confidence or {}).get("_clause_map", {})
    r = requirement(req)
    origin = AREAS.get(req.get("area") or "Kothrud", AREAS["Kothrud"])
    room_cat = req.get("room_category") or "twin"
    max_km = float(req.get("max_distance_km") or 25)

    rows, excluded = [], []
    for h in hospitals:
        pk = (h.packages or {}).get(proc)
        dist = round(haversine(origin, (h.lat, h.lon)), 1)
        if not pk:
            excluded.append({"id": h.id, "name": h.name, "reason": f"Does not offer {label(proc).lower()}"})
            continue
        if dist > max_km:
            excluded.append({"id": h.id, "name": h.name, "reason": f"{dist} km away (limit {max_km:g} km)"})
            continue
        if req.get("nabh_only") and not h.nabh:
            excluded.append({"id": h.id, "name": h.name, "reason": "Not NABH accredited"})
            continue
        eh = engine_hospital(h, proc, room_cat, dist)
        rent = eh.room_rent
        res = D.check_eligibility(r, cov, eh)
        v = D.verdict(res)
        if v == "not covered":
            failed = [x for x in res if not x.passed and x.blocking]
            excluded.append(
                {
                    "id": h.id,
                    "name": h.name,
                    "reason": "; ".join(x.reason for x in failed),
                    "clause": failed[0].clause_id if failed else None,
                    "coverage_block": True,
                }
            )
            continue
        est = D.estimate_oop(r, cov, eh)
        x = D.features(r, cov, eh, est)
        x["rating"] = max(0.0, min(1.0, (h.rating - 3) / 2))
        rows.append({"h": h, "eh": eh, "res": res, "verdict": v, "est": est, "x": x, "rent": rent})

    results = []
    if rows:
        X = np.array([[row["x"][f] for f in FEATURES] for row in rows])
        scores, phi, base = ranker.score(X)
        order = np.argsort(-scores)
        for rank, i in enumerate(order, 1):
            row = rows[i]
            h, est = row["h"], row["est"]
            item = {
                "rank": rank,
                "id": h.id,
                "name": h.name,
                "area": h.area,
                "lat": h.lat,
                "lon": h.lon,
                "phone": h.phone,
                "beds": h.beds,
                "rating": h.rating,
                "nabh": h.nabh,
                "distance_km": row["eh"].distance_km,
                "verdict": row["verdict"],
                "cashless": h.id in cov.network,
                "room_category": room_cat,
                "room_label": ROOM_CATEGORIES.get(room_cat, room_cat),
                "room_rent": row["rent"],
                "room_limit": round(cov.room_limit),
                "stay_days": row["eh"].stay_days,
                "sum_insured": cov.sum_insured,
                "score": round(float(scores[i]), 4),
                "base": round(base, 4),
                "features": {f: round(row["x"][f], 4) for f in FEATURES},
                "contrib": {f: round(float(phi[i][j]), 4) for j, f in enumerate(FEATURES)},
                "cost": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in asdict(est).items()},
                "rules": [
                    {
                        "rule": x.rule,
                        "passed": x.passed,
                        "reason": x.reason,
                        "clause": x.clause_id,
                        "blocking": x.blocking,
                    }
                    for x in row["res"]
                ],
                "within_budget": est.oop <= r.budget,
                "room_options": room_options(r, cov, row["eh"], h.rooms or {}),
            }
            item["explanation"] = explain.template(item, label(proc), cm)
            results.append(item)

    # evidence: clauses retrieved for each rule that fired, shared by all hospitals
    idx = retrieval.index_for(p)
    evidence = {}
    rule_names = {x.rule for row in rows for x in row["res"]} or {"permanent_exclusion", "specific_waiting_period"}
    for rule in sorted(rule_names | {"room_rent", "copay", "sub_limit"}):
        evidence[rule] = idx.search(retrieval.query_for(rule, label(proc)))

    blocked = [e for e in excluded if e.get("coverage_block")]
    summary = None
    if not results and blocked:
        summary = {"status": "not_covered", "reason": blocked[0]["reason"], "clause": blocked[0].get("clause")}
    return {
        "procedure": proc,
        "procedure_label": label(proc),
        "results": results,
        "excluded": excluded,
        "summary": summary,
        "evidence": evidence,
        "ranker": ranker.kind,
        "retrieval": idx.dense_name,
        "coverage": {
            "sum_insured": cov.sum_insured,
            "room_limit": round(cov.room_limit),
            "copay_pct": cov.copay_pct,
            "copay_min_age": cov.copay_min_age,
            "deductible": cov.deductible,
            "policy_start": cov.policy_start.isoformat(),
            "network_count": len(cov.network),
        },
        "latency_ms": int((time.perf_counter() - t0) * 1000),
    }
