"""Evaluation metrics. Pure functions, no app state, unit-tested in tests/test_evaluation.py."""

from __future__ import annotations

import math
import re
from collections import defaultdict

# Fields that describe the user's situation, not the policy wording.
NOT_POLICY_FACTS = {"si_used"}


def _norm(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, int | float):
        return round(float(v), 6)
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v).strip().lower()
    return v


def facts(coverage: dict, evidence: dict | None = None) -> set[tuple]:
    """Flatten a coverage record into atomic, comparable facts.

    ("sum_insured", 500000.0), ("specific_waits", "cataract", 24.0), ("exclusions", "cosmetic_surgery") ...

    With `evidence` (field -> source clause), fields without a source are left
    out: they were filled from a regulatory default, not read from the document,
    so they count neither for nor against extraction quality."""
    out: set[tuple] = set()
    for k, v in coverage.items():
        if k.startswith("_") or k in NOT_POLICY_FACTS:
            continue
        if evidence is not None and evidence.get(k) is None:
            continue
        if v is None or v == {} or v == []:
            continue
        if isinstance(v, dict):
            out |= {(k, kk, _norm(vv)) for kk, vv in v.items()}
        elif isinstance(v, list):
            out |= {(k, _norm(x)) for x in v}
        else:
            out.add((k, _norm(v)))
    return out


def prf(pred: set, gold: set) -> dict:
    tp, fp, fn = len(pred & gold), len(pred - gold), len(gold - pred)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "tp": tp, "fp": fp, "fn": fn}


def prf_by_field(pred: set, gold: set) -> dict[str, dict]:
    fields = defaultdict(lambda: (set(), set()))
    for fact in pred:
        fields[fact[0]][0].add(fact)
    for fact in gold:
        fields[fact[0]][1].add(fact)
    return {f: prf(p, g) for f, (p, g) in sorted(fields.items())}


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant) if relevant else 0.0


def hit_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return 1.0 if set(ranked[:k]) & relevant else 0.0


def reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    for i, code in enumerate(ranked, 1):
        if code in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    dcg = sum(1.0 / math.log2(i + 1) for i, c in enumerate(ranked[:k], 1) if c in relevant)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return dcg / ideal if ideal else 0.0


def mean(xs: list[float]) -> float:
    return round(sum(xs) / len(xs), 4) if xs else 0.0


def cited_codes(text: str) -> list[str]:
    return re.findall(r"\[([A-Za-z]+-?[\w.]+)\]", text)
