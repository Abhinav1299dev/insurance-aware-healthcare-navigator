"""Evaluation harness: metric correctness and a regression gate on the sample gold set."""

import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.setdefault("UPLOAD_DIR", f"{_tmp}/up")
os.environ.setdefault("MODEL_DIR", f"{_tmp}/models")

import json  # noqa: E402

import pytest  # noqa: E402

from evaluation import metrics as M  # noqa: E402


def test_facts_flatten_and_skip_defaults():
    cov = {
        "sum_insured": 500000,
        "specific_waits": {"cataract": 24},
        "exclusions": ["cosmetic_surgery"],
        "deductible": 0,
        "si_used": 1000,
        "copay_min_age": None,
    }
    assert M.facts(cov) == {
        ("sum_insured", 500000.0),
        ("specific_waits", "cataract", 24.0),
        ("exclusions", "cosmetic_surgery"),
        ("deductible", 0.0),
    }
    ev = {"sum_insured": "C-03", "specific_waits": "C-21", "exclusions": "C-40", "deductible": None}
    assert ("deductible", 0.0) not in M.facts(cov, ev)  # regulatory default, not extracted


def test_prf():
    r = M.prf({1, 2, 3}, {2, 3, 4, 5})
    assert (r["tp"], r["fp"], r["fn"]) == (2, 1, 2)
    assert r["precision"] == pytest.approx(2 / 3, abs=1e-4) and r["recall"] == 0.5
    assert M.prf(set(), set())["f1"] == 0.0


def test_ranking_metrics():
    ranked = ["a", "b", "c", "d"]
    assert M.hit_at_k(ranked, {"c"}, 2) == 0.0 and M.hit_at_k(ranked, {"c"}, 3) == 1.0
    assert M.recall_at_k(ranked, {"a", "d", "z"}, 4) == pytest.approx(2 / 3)
    assert M.reciprocal_rank(ranked, {"c", "d"}) == pytest.approx(1 / 3)
    assert M.ndcg_at_k(ranked, {"a"}, 4) == 1.0
    assert M.ndcg_at_k(["x", "a"], {"a"}, 4) == pytest.approx(1 / 1.5849625, abs=1e-6)


def test_sample_gold_set_regression_gate(tmp_path):
    """The two sample policies must stay fully correct. They were written with the rule extractor,
    so this guards against regressions; it does not measure accuracy on real policies."""
    from evaluation.run import main

    r = main(["--out", str(tmp_path)])
    o = r["overall"]
    assert o["extraction_micro"]["f1"] == 1.0
    assert o["decision_verdict_accuracy"] == 1.0 and o["false_reassurance"] == 0
    assert o["rule_evidence_hit_rate"] == 1.0 and o["citation_correctness"] == 1.0
    assert o["retrieval"]["hybrid + expansion (app)"]["recall@4"] >= 0.85
    assert (tmp_path / "report.md").exists() and json.loads((tmp_path / "report.json").read_text())


def test_harness_detects_wrong_gold(tmp_path):
    from evaluation.run import HERE, main

    g = json.loads((HERE / "gold" / "suraksha_sample.json").read_text())
    g["coverage"]["sum_insured"] = 300000
    (tmp_path / "gold").mkdir()
    (tmp_path / "gold" / "g.json").write_text(json.dumps(g))
    r = main(["--gold", str(tmp_path / "gold"), "--out", str(tmp_path / "out")])
    e = r["policies"]["suraksha_sample"]["extraction"]
    assert ["sum_insured", 300000.0] in e["missed"] and ["sum_insured", 500000.0] in e["wrong_or_extra"]
