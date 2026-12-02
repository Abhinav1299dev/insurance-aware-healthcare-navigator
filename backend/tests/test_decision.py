from datetime import date

import pytest

from app.engine.decision import Coverage, Hospital, Requirement, check_eligibility, estimate_oop, rank, verdict

CLAUSES = {"initial": "C-19", "specific": "C-21", "ped": "C-22", "exclusion": "C-40", "network": "C-31", "si": "C-03"}


def cov(**kw):
    base = dict(
        sum_insured=500000,
        room_rent_pct=0.01,
        copay_pct=0.10,
        copay_min_age=60,
        specific_waits={"knee_replacement": 24, "cataract": 24},
        exclusions=["cosmetic_surgery"],
        sub_limits={"knee_replacement": 150000},
        network=["H1", "H2"],
        policy_start=date(2023, 3, 15),
        clauses=CLAUSES,
    )
    base.update(kw)
    return Coverage(**base)


def hosp(id="H1", package=160000, share=100000 / 160000, room=8000, days=3, dist=4.2, nabh=True, vol=0.6):
    return Hospital(id, f"Hospital {id}", package, share, room, days, dist, nabh, vol)


# TC06: specific waiting period not yet over
def test_tc06_waiting_period_not_over():
    c = cov(policy_start=date(2026, 1, 10))
    r = Requirement("knee_replacement", date(2027, 1, 12), age=63)
    res = check_eligibility(r, c, hosp())
    assert verdict(res) == "not covered"
    failed = [x for x in res if not x.passed]
    assert failed[0].rule == "specific_waiting_period" and failed[0].clause_id == "C-21"


def test_waiting_period_boundary_exactly_24_months():
    c = cov(policy_start=date(2025, 1, 12))
    r = Requirement("knee_replacement", date(2027, 1, 12), age=63)
    assert verdict(check_eligibility(r, c, hosp())) == "eligible, cashless"


def test_initial_waiting_period_accident_exempt():
    c = cov(policy_start=date(2026, 12, 20))
    r = Requirement("fracture_fixation", date(2026, 12, 28), age=40)
    assert verdict(check_eligibility(r, c, hosp())) == "not covered"
    r.accident = True
    assert verdict(check_eligibility(r, c, hosp())) == "eligible, cashless"


def test_ped_waiting_period():
    c = cov(policy_start=date(2025, 6, 1))
    r = Requirement("cataract", date(2027, 7, 1), age=63, declared_ped=["diabetes"], ped_related=True)
    res = check_eligibility(r, c, hosp())
    assert verdict(res) == "not covered"
    assert any(x.rule == "ped_waiting_period" and not x.passed for x in res)


# TC07: non-network hospital -> reimbursement only
def test_tc07_non_network_hospital():
    r = Requirement("appendectomy", date(2027, 1, 12), age=63)
    assert verdict(check_eligibility(r, cov(), hosp(id="H9"))) == "eligible, reimbursement only"


# TC14: excluded procedure
def test_tc14_excluded_procedure():
    r = Requirement("cosmetic_surgery", date(2027, 1, 12), age=35)
    res = check_eligibility(r, cov(), hosp())
    assert verdict(res) == "not covered"
    assert [x.clause_id for x in res if not x.passed] == ["C-40"]


# TC08: room-rent proration (worked example, private room)
def test_tc08_room_rent_proration():
    r = Requirement("appendectomy", date(2027, 1, 12), age=63)
    e = estimate_oop(r, cov(), hosp(package=160000, share=100000 / 160000, room=8000))
    assert e.proration_factor == pytest.approx(0.625)
    assert e.after_proration == pytest.approx(122500)
    assert e.claim == pytest.approx(110250)
    assert e.oop == pytest.approx(49750)


# TC09: twin-sharing room, no proration
def test_tc09_no_proration():
    r = Requirement("appendectomy", date(2027, 1, 12), age=63)
    e = estimate_oop(r, cov(), hosp(package=149500, share=89500 / 149500, room=4500))
    assert e.proration_factor == 1.0
    assert e.claim == pytest.approx(134550)
    assert e.oop == pytest.approx(14950)


def test_sub_limit_and_copay_age_rule():
    r = Requirement("knee_replacement", date(2027, 1, 12), age=63)
    e = estimate_oop(r, cov(), hosp(package=210000, share=0.4, room=4500))
    assert e.after_sub_limit == 150000 and e.claim == pytest.approx(135000) and e.oop == pytest.approx(75000)
    r.age = 45
    assert estimate_oop(r, cov(), hosp(package=210000, share=0.4, room=4500)).claim == pytest.approx(150000)


def test_deductible_and_exhausted_sum_insured():
    r = Requirement("appendectomy", date(2027, 1, 12), age=40)
    e = estimate_oop(r, cov(deductible=25000, si_used=480000), hosp(package=100000, share=0.5, room=4000))
    assert e.after_deductible == pytest.approx(75000)
    assert e.claim == pytest.approx(20000)


# TC10: factor contributions add up to score minus base value
def test_tc10_contributions_sum_to_score():
    r = Requirement("knee_replacement", date(2027, 1, 12), age=63, budget=100000)
    hs = [
        hosp("H1", 210000, 0.4, 4500, 5, 4.2, True, 0.7),
        hosp("H2", 245000, 0.4, 6000, 5, 9.8, True, 0.8),
        hosp("H9", 195000, 0.4, 4000, 5, 6.1, False, 0.9),
    ]
    rows = rank(r, cov(), hs)
    assert [x["rank"] for x in rows] == [1, 2, 3]
    for x in rows:
        assert x["base"] + sum(x["contrib"].values()) == pytest.approx(x["score"])
    assert rows[0]["score"] >= rows[1]["score"] >= rows[2]["score"]


def test_no_eligible_hospital_returns_empty():
    r = Requirement("cosmetic_surgery", date(2027, 1, 12), age=35)
    assert rank(r, cov(), [hosp()]) == []
