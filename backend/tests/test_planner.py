"""Planner (cover timeline, room options) must agree with the decision rules."""

from datetime import date, timedelta

import pytest

from app.engine import decision as D
from app.engine.planner import add_months, cover_timeline, covered_from, room_options


def cov(**kw) -> D.Coverage:
    base = dict(
        sum_insured=500000,
        room_rent_pct=0.01,
        copay_pct=0.1,
        copay_min_age=60,
        specific_waits={"knee_replacement": 24, "cataract": 12},
        exclusions=["cosmetic_surgery"],
        sub_limits={"knee_replacement": 150000},
        policy_start=date(2026, 6, 10),
        clauses={"specific": "S-7", "exclusion": "C-40", "initial": "C-10"},
    )
    base.update(kw)
    return D.Coverage(**base)


@pytest.mark.parametrize(
    ("start", "months", "expected"),
    [
        (date(2026, 6, 10), 24, date(2028, 6, 10)),
        (date(2026, 1, 31), 1, date(2026, 3, 1)),  # 28 Feb is not yet a full month
        (date(2024, 1, 31), 1, date(2024, 3, 1)),  # leap year: 29 Feb is not either
        (date(2026, 11, 15), 2, date(2027, 1, 15)),
    ],
)
def test_add_months(start, months, expected):
    assert add_months(start, months) == expected


@pytest.mark.parametrize("start", [date(2026, 1, 31), date(2026, 3, 31), date(2026, 6, 10), date(2025, 8, 29)])
@pytest.mark.parametrize("proc", ["knee_replacement", "cataract", "hernia_repair"])
def test_covered_from_is_the_first_day_the_rules_pass(start, proc):
    c = cov(policy_start=start)
    h = D.Hospital("H", "H", 100000, 0.4, 3000, 3, 1.0, True, 0.5)
    when = covered_from(c, proc)

    def blocked(day):
        res = D.check_eligibility(D.Requirement(proc, day, 40), c, h)
        return D.verdict(res) == "not covered"

    assert not blocked(when)
    assert blocked(when - timedelta(days=1))


def test_timeline_statuses_and_order():
    t = cover_timeline(cov(), date(2026, 12, 3))
    by = {x["procedure"]: x for x in t["items"]}
    assert by["cosmetic_surgery"]["status"] == "excluded" and by["cosmetic_surgery"]["clause"] == "C-40"
    knee = by["knee_replacement"]
    assert knee["status"] == "waiting" and knee["covered_from"] == "2028-06-10" and knee["clause"] == "S-7"
    assert knee["sub_limit"] == 150000
    assert by["hernia_repair"]["status"] == "covered"
    statuses = [x["status"] for x in t["items"]]
    assert statuses == sorted(statuses, key=["waiting", "covered", "excluded"].index)
    assert sum(t["counts"].values()) == len(t["items"])


def test_room_options_match_the_estimator():
    c = cov()
    r = D.Requirement("hernia_repair", date(2027, 1, 1), 45)
    h = D.Hospital("H", "H", 100000, 0.45, 6000, 3, 1.0, True, 0.5)
    opts = room_options(r, c, h, {"private": 9000, "general": 2000, "twin": 6000})
    assert [o["category"] for o in opts] == ["general", "twin", "private"]
    twin = next(o for o in opts if o["category"] == "twin")
    assert twin["oop"] == pytest.approx(D.estimate_oop(r, c, h).oop)
    assert opts[0]["within_limit"] and not opts[2]["within_limit"]
    assert opts[0]["oop"] < twin["oop"] < opts[2]["oop"]  # proportionate deduction grows with rent
