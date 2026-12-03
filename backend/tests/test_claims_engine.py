"""Cashless claim state machine and IRDAI service-level clocks."""

from datetime import UTC, datetime, timedelta

import pytest

from app.engine import claims as C

DOCS = list(C.REQUIRED_DOCS)


def test_happy_path():
    s = C.apply(C.INTIMATED, "submit", "staff", documents=DOCS)
    s = C.apply(s, "approve", "insurer", amount=135000, limit=135000)
    s = C.apply(s, "discharge", "staff", amount=230000)
    assert C.apply(s, "settle", "insurer", amount=135000, limit=135000) == C.SETTLED


@pytest.mark.parametrize(
    ("status", "action", "role", "kw", "msg"),
    [
        (C.INTIMATED, "approve", "insurer", {"amount": 1}, "Cannot approve"),
        (C.PREAUTH_SUBMITTED, "approve", "staff", {"amount": 1}, "Only insurer or admin"),
        (C.PREAUTH_SUBMITTED, "approve", "patient", {"amount": 1}, "Only"),
        (C.PREAUTH_SUBMITTED, "reject", "insurer", {"note": "  "}, "note is required"),
        (C.PREAUTH_SUBMITTED, "query", "insurer", {}, "note is required"),
        (C.PREAUTH_SUBMITTED, "approve", "insurer", {"amount": 0}, "greater than zero"),
        (C.PREAUTH_SUBMITTED, "approve", "insurer", {"amount": 200000, "limit": 135000}, "exceeds"),
        (C.INTIMATED, "submit", "staff", {"documents": DOCS[:2]}, "Confirm these documents"),
        (C.SETTLED, "cancel", "patient", {}, "Cannot cancel"),
        (C.APPROVED, "cancel", "patient", {}, "Cannot cancel"),
    ],
)
def test_invalid_actions_are_refused(status, action, role, kw, msg):
    with pytest.raises(C.ClaimError, match=msg):
        C.apply(status, action, role, **kw)


def test_query_loop_and_allowed_actions():
    s = C.apply(C.PREAUTH_SUBMITTED, "query", "insurer", note="Send the MRI report")
    assert s == C.QUERY
    assert [a["action"] for a in C.allowed_actions(s, "staff")] == ["respond"]
    assert [a["action"] for a in C.allowed_actions(s, "patient")] == ["cancel"]
    assert C.allowed_actions(s, "insurer") == []
    assert C.apply(s, "respond", "staff", note="MRI attached") == C.PREAUTH_SUBMITTED


def test_sla_clocks_restart_after_a_query():
    t0 = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)

    def m(n):
        return t0 + timedelta(minutes=n)

    events = [
        (C.INTIMATED, m(0)),
        (C.PREAUTH_SUBMITTED, m(5)),
        (C.QUERY, m(45)),  # decided in 40 min
        (C.PREAUTH_SUBMITTED, m(200)),
        (C.APPROVED, m(290)),  # 90 min: SLA missed
        (C.FINAL_SUBMITTED, m(3000)),
    ]
    s = C.slas(events)
    assert [x.stage for x in s] == [C.PREAUTH_SUBMITTED, C.PREAUTH_SUBMITTED, C.FINAL_SUBMITTED]
    now = m(3100)
    assert s[0].as_dict(now)["minutes"] == 40 and s[0].as_dict(now)["met"]
    assert s[1].as_dict(now)["minutes"] == 90 and not s[1].as_dict(now)["met"]
    assert s[2].as_dict(now)["running"] and s[2].as_dict(now)["met"]  # 100 of 180 minutes so far


def test_upload_during_decision_does_not_restart_the_clock():
    t0 = datetime(2027, 1, 18, 9, 0, tzinfo=UTC)
    events = [
        (C.INTIMATED, t0),
        (C.PREAUTH_SUBMITTED, t0 + timedelta(minutes=5)),
        (C.PREAUTH_SUBMITTED, t0 + timedelta(minutes=30)),  # document uploaded while waiting
        (C.APPROVED, t0 + timedelta(minutes=50)),
    ]
    (s,) = C.slas(events)
    assert s.started == t0 + timedelta(minutes=5) and s.ended == t0 + timedelta(minutes=50)


def test_cancel_before_a_decision_voids_the_clock():
    t0 = datetime(2027, 1, 18, 9, 0, tzinfo=UTC)
    events = [
        (C.INTIMATED, t0),
        (C.PREAUTH_SUBMITTED, t0 + timedelta(minutes=5)),
        (C.CANCELLED, t0 + timedelta(minutes=20)),
    ]
    assert C.slas(events) == []


def test_rupees_and_insurer_matching():
    from app.engine.money import inr, same_insurer

    assert (
        inr(150000) == "₹1,50,000"
        and inr(999) == "₹999"
        and inr(12345678) == "₹1,23,45,678"
        and inr(-5000) == "-₹5,000"
    )
    assert same_insurer("Suraksha General Insurance Co. Ltd.", "suraksha general insurance co ltd")
    assert not same_insurer("Suraksha General Insurance", "Suraksha Health Ltd")
    assert not same_insurer("", "")
