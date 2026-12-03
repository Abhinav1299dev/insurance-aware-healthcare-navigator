"""M3 + M5 decision core for the P51 prototype.

Deterministic eligibility rules, out-of-pocket estimation (Eqs. 7.3-7.7 of the
report) and a transparent linear ranking score with exact per-factor
contributions (Eq. 7.8). Pure Python, no external dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.engine.money import inr

# Regulatory defaults, used only when a policy is silent on a term.
# IRDAI Master Circular on Health Insurance Business (29 May 2024) caps the
# pre-existing disease waiting period at 36 months (previously 48).
PED_WAIT_MAX_MONTHS = 36
INITIAL_WAIT_DAYS = 30


# ----------------------------------------------------------------- data types
@dataclass
class Coverage:
    sum_insured: int
    room_rent_pct: float  # daily room limit as a fraction of sum insured
    copay_pct: float = 0.0
    copay_min_age: int | None = None
    deductible: int = 0
    initial_wait_days: int = INITIAL_WAIT_DAYS
    ped_wait_months: int = PED_WAIT_MAX_MONTHS
    specific_waits: dict[str, int] = field(default_factory=dict)  # procedure -> months
    exclusions: list[str] = field(default_factory=list)  # excluded procedures
    sub_limits: dict[str, int] = field(default_factory=dict)  # procedure -> amount
    network: list[str] = field(default_factory=list)  # hospital ids
    policy_start: date = date(2020, 1, 1)
    si_used: int = 0
    clauses: dict[str, str] = field(default_factory=dict)  # rule key -> clause id

    @property
    def room_limit(self) -> float:
        return self.sum_insured * self.room_rent_pct


@dataclass
class Requirement:
    procedure: str
    admission: date
    age: int
    declared_ped: list[str] = field(default_factory=list)
    ped_related: bool = False
    accident: bool = False
    budget: int = 100000


@dataclass
class Hospital:
    id: str
    name: str
    package: int  # estimated bill for the procedure (B)
    proportional_share: float  # share of B subject to proportionate deduction
    room_rent: int  # daily rent of the chosen room category (r)
    stay_days: int
    distance_km: float
    nabh: bool
    volume: float  # normalised specialty volume, 0..1


@dataclass
class RuleResult:
    rule: str
    passed: bool
    reason: str
    clause_id: str | None = None
    blocking: bool = True


def months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month) - (1 if b.day < a.day else 0)


# ----------------------------------------------------------------- eligibility
def check_eligibility(req: Requirement, cov: Coverage, h: Hospital) -> list[RuleResult]:
    out: list[RuleResult] = []
    c = cov.clauses
    days = (req.admission - cov.policy_start).days
    ok = req.accident or days >= cov.initial_wait_days
    out.append(
        RuleResult(
            "initial_waiting_period",
            ok,
            f"{days} days since policy start (needs {cov.initial_wait_days})",
            c.get("initial"),
        )
    )
    m = months_between(cov.policy_start, req.admission)
    need = cov.specific_waits.get(req.procedure)
    if need is not None:
        out.append(
            RuleResult(
                "specific_waiting_period",
                m >= need,
                f"{m} months completed of {need} required for {req.procedure.replace('_', ' ')}",
                c.get("specific"),
            )
        )
    if req.ped_related and req.declared_ped:
        out.append(
            RuleResult(
                "ped_waiting_period",
                m >= cov.ped_wait_months,
                f"{m} months completed of {cov.ped_wait_months} for pre-existing disease",
                c.get("ped"),
            )
        )
    excl = req.procedure in cov.exclusions
    out.append(
        RuleResult(
            "permanent_exclusion",
            not excl,
            f"{req.procedure.replace('_', ' ')} is {'excluded' if excl else 'not excluded'}",
            c.get("exclusion"),
        )
    )
    net = h.id in cov.network
    out.append(
        RuleResult(
            "network_cashless",
            net,
            "network hospital: cashless" if net else "not in network: reimbursement only",
            c.get("network"),
            blocking=False,
        )
    )
    out.append(
        RuleResult(
            "sum_insured_available",
            cov.sum_insured - cov.si_used > 0,
            f"{inr(cov.sum_insured - cov.si_used)} remaining",
            c.get("si"),
        )
    )
    return out


def verdict(results: list[RuleResult]) -> str:
    if any(not r.passed and r.blocking for r in results):
        return "not covered"
    if any(not r.passed for r in results):
        return "eligible, reimbursement only"
    return "eligible, cashless"


# ----------------------------------------------------------------- cost
@dataclass
class CostEstimate:
    bill: int
    after_proration: float
    after_sub_limit: float
    after_deductible: float
    claim: float
    oop: float
    proration_factor: float
    copay_applied: float


def estimate_oop(req: Requirement, cov: Coverage, h: Hospital) -> CostEstimate:
    B = h.package
    bp = B * h.proportional_share
    bn = B - bp
    factor = min(1.0, cov.room_limit / h.room_rent) if h.room_rent else 1.0
    b1 = bn + bp * factor  # Eq. 7.3
    b2 = min(b1, cov.sub_limits.get(req.procedure, float("inf")))  # Eq. 7.4
    b3 = max(0.0, b2 - cov.deductible)  # Eq. 7.5
    c = cov.copay_pct if (cov.copay_min_age is None or req.age > cov.copay_min_age) else 0.0
    claim = min(b3 * (1 - c), cov.sum_insured - cov.si_used)  # Eq. 7.6
    return CostEstimate(B, b1, b2, b3, round(claim, 2), round(B - claim, 2), factor, c)  # Eq. 7.7


# ----------------------------------------------------------------- ranking
WEIGHTS = {"cashless": 0.30, "affordability": 0.30, "proximity": 0.15, "nabh": 0.10, "volume": 0.15}
D_MAX = 20.0


def features(req: Requirement, cov: Coverage, h: Hospital, est: CostEstimate) -> dict[str, float]:
    return {
        "cashless": 1.0 if h.id in cov.network else 0.0,
        "affordability": max(0.0, 1 - est.oop / max(req.budget, 1) / 2),
        "proximity": max(0.0, 1 - h.distance_km / D_MAX),
        "nabh": 1.0 if h.nabh else 0.0,
        "volume": h.volume,
    }


def rank(req: Requirement, cov: Coverage, hospitals: list[Hospital]) -> list[dict]:
    rows = []
    for h in hospitals:
        res = check_eligibility(req, cov, h)
        v = verdict(res)
        if v == "not covered":
            continue
        est = estimate_oop(req, cov, h)
        rows.append({"hospital": h, "rules": res, "verdict": v, "cost": est, "x": features(req, cov, h, est)})
    if not rows:
        return []
    base = {k: sum(r["x"][k] for r in rows) / len(rows) for k in WEIGHTS}
    phi0 = sum(WEIGHTS[k] * base[k] for k in WEIGHTS)
    for r in rows:
        r["contrib"] = {k: WEIGHTS[k] * (r["x"][k] - base[k]) for k in WEIGHTS}  # exact for a linear model
        r["score"] = phi0 + sum(r["contrib"].values())  # Eq. 7.9
        r["base"] = phi0
    rows.sort(key=lambda r: r["score"], reverse=True)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows
