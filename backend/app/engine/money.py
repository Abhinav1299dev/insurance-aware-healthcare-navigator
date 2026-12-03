"""Rupee amounts as Indians write them: ₹1,23,45,678."""

from __future__ import annotations

import re


def inr(x: float) -> str:
    """Indian digit grouping with the rupee sign: inr(150000) == "₹1,50,000"."""
    n = int(round(x))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = head + "," + tail
    return ("-" if n < 0 else "") + "₹" + s


def same_insurer(a: str | None, b: str | None) -> bool:
    """Exact company match, ignoring case, punctuation and spacing ("Co. Ltd." == "co ltd")."""
    key = lambda s: " ".join(re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).split())  # noqa: E731
    return bool(key(a)) and key(a) == key(b)
