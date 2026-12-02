"""Evaluate the pipeline against hand-annotated gold policies.

    cd backend
    python -m evaluation.run                      # all gold files in evaluation/gold
    python -m evaluation.run --gold my_gold_dir --out evaluation/results

Measures, per policy and overall:
  1. Extraction (M2): fact-level precision / recall / F1 against the gold
     coverage, per field, with every miss and false value listed.
  2. Retrieval (M4): Hit@1, Recall@3, Recall@4 (the app's k), MRR and nDCG@4
     for hand-written questions, with an ablation: hybrid vs BM25-only vs
     dense-only, with and without synonym expansion.
  3. Rule evidence (M4->M5): does the query the rule engine issues for each
     rule retrieve the clause that governs that rule?
  4. Decisions (M3): the decision engine run on extracted coverage vs on gold
     coverage over a grid of procedures, dates, ages and hospitals. Reports
     verdict accuracy, false reassurance (system says covered, gold says not),
     missed cover, and out-of-pocket error.
  5. Explanations (M5): citation validity (cited clause exists), citation
     correctness (cited clause is the one that governs the rule) and the
     validator pass rate.

Writes report.json and report.md to --out. Uses the Claude steps only if
LLM_ENABLED/ANTHROPIC_API_KEY say so (the report records which was used)."""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace

from app import sample_data
from app.config import get_settings
from app.engine import decision as D
from app.engine.catalog import PROCEDURES, label
from app.services import explain, extract, ingest, llm_status, retrieval
from app.services.recommend import coverage_from_policy, recommend
from evaluation import metrics as M

HERE = Path(__file__).resolve().parent
RETRIEVAL_VARIANTS = [
    ("hybrid + expansion (app)", "hybrid", True),
    ("hybrid, no expansion", "hybrid", False),
    ("BM25 + expansion", "bm25", True),
    ("BM25 only (baseline)", "bm25", False),
    ("dense + expansion", "dense", True),
]
# Procedure used for rules whose query names a procedure.
RULE_PROCEDURE = {
    "specific_waiting_period": "knee_replacement",
    "permanent_exclusion": "cosmetic_surgery",
    "sub_limit": "cataract",
}
DECISION_DATES = ["2026-07-01", "2027-01-18", "2028-09-01"]
DECISION_AGES = [45, 63]


def load_gold(gold_dir: Path) -> list[dict]:
    golds = []
    for f in sorted(gold_dir.glob("*.json")):
        g = json.loads(f.read_text(encoding="utf-8"))
        g["_dir"] = f.parent
        golds.append(g)
    if not golds:
        raise SystemExit(f"No gold files in {gold_dir}")
    return golds


def pdf_bytes(g: dict) -> bytes:
    src = g["source"]
    if "sample" in src:
        return sample_data.make_pdf(getattr(sample_data, src["sample"]))
    return (g["_dir"] / src["pdf"]).read_bytes()


# ---------------------------------------------------------------- 1. extraction
def eval_extraction(g: dict, ex: dict) -> dict:
    pred = M.facts(ex["values"], ex["evidence"])
    gold = M.facts(g["coverage"])
    return {
        **M.prf(pred, gold),
        "by_field": M.prf_by_field(pred, gold),
        "missed": sorted(map(list, gold - pred)),
        "wrong_or_extra": sorted(map(list, pred - gold)),
    }


# ---------------------------------------------------------------- 2-3. retrieval
def eval_retrieval(g: dict, index: retrieval.HybridIndex) -> dict:
    n = len(index.docs)
    out = {}
    for name, mode, exp in RETRIEVAL_VARIANTS:
        rows = []
        for q in g["queries"]:
            ranked = [r["code"] for r in index.search(q["q"], k=n, mode=mode, expand_query=exp)]
            rel = set(q["relevant"])
            rows.append(
                {
                    "q": q["q"],
                    "relevant": q["relevant"],
                    "top4": ranked[:4],
                    "hit@1": M.hit_at_k(ranked, rel, 1),
                    "recall@3": M.recall_at_k(ranked, rel, 3),
                    "recall@4": M.recall_at_k(ranked, rel, 4),
                    "rr": M.reciprocal_rank(ranked, rel),
                    "ndcg@4": M.ndcg_at_k(ranked, rel, 4),
                }
            )
        out[name] = {
            "queries": len(rows),
            **{m: M.mean([r[m] for r in rows]) for m in ("hit@1", "recall@3", "recall@4", "ndcg@4")},
            "mrr": M.mean([r["rr"] for r in rows]),
            "failures": [r for r in rows if r["recall@4"] < 1.0],
        }
    return out


def eval_rule_evidence(g: dict, index: retrieval.HybridIndex) -> dict:
    k = get_settings().top_k
    rows = []
    for rule, clause in g["rule_clauses"].items():
        proc = RULE_PROCEDURE.get(rule, "knee_replacement")
        ranked = [r["code"] for r in index.search(retrieval.query_for(rule, label(proc)), k=len(index.docs))]
        rank = ranked.index(clause) + 1 if clause in ranked else None
        rows.append({"rule": rule, "gold_clause": clause, "rank": rank, "in_top_k": bool(rank and rank <= k)})
    return {"k": k, "hit_rate": M.mean([float(r["in_top_k"]) for r in rows]), "rules": rows}


# ---------------------------------------------------------------- 4. decisions
def _hospitals() -> list[SimpleNamespace]:
    return [SimpleNamespace(**h) for h in sample_data.hospitals()]


def _policy_ns(pid: int, coverage: dict, insurer: str, segs=None, clause_map=None) -> SimpleNamespace:
    clauses = [
        SimpleNamespace(id=i, code=s.code, title=s.title, page=s.page, text=s.text) for i, s in enumerate(segs or [])
    ]
    return SimpleNamespace(
        id=pid, coverage=coverage, insurer=insurer, clauses=clauses, confidence={"_clause_map": clause_map or {}}
    )


def eval_decisions(g: dict, ex: dict) -> dict:
    hospitals = _hospitals()
    cov_pred = coverage_from_policy(_policy_ns(0, ex["values"], g["insurer"]), hospitals)
    cov_gold = coverage_from_policy(_policy_ns(0, g["coverage"], g["insurer"]), hospitals)
    n = correct = false_reassurance = missed_cover = 0
    oop_err, within_1000, mistakes = [], 0, []
    for proc in PROCEDURES:
        for adm in DECISION_DATES:
            for age in DECISION_AGES:
                req = D.Requirement(proc, date.fromisoformat(adm), age)
                for h in hospitals:
                    pk = (h.packages or {}).get(proc)
                    if not pk:
                        continue
                    eh = D.Hospital(
                        h.id,
                        h.name,
                        int(pk["package"]),
                        float(pk.get("share", 0.4)),
                        int(h.rooms.get("twin") or min(h.rooms.values())),
                        int(pk.get("days", 3)),
                        5.0,
                        h.nabh,
                        0.5,
                    )
                    vp = D.verdict(D.check_eligibility(req, cov_pred, eh))
                    vg = D.verdict(D.check_eligibility(req, cov_gold, eh))
                    n += 1
                    correct += vp == vg
                    if vp != "not covered" and vg == "not covered":
                        false_reassurance += 1
                    if vp == "not covered" and vg != "not covered":
                        missed_cover += 1
                    if vp != vg and len(mistakes) < 15:
                        mistakes.append(
                            {
                                "procedure": proc,
                                "admission": adm,
                                "age": age,
                                "hospital": h.id,
                                "system": vp,
                                "gold": vg,
                            }
                        )
                    if vp != "not covered" and vg != "not covered":
                        e = abs(D.estimate_oop(req, cov_pred, eh).oop - D.estimate_oop(req, cov_gold, eh).oop)
                        oop_err.append(e)
                        within_1000 += e <= 1000
    return {
        "cases": n,
        "verdict_accuracy": round(correct / n, 4) if n else None,
        "false_reassurance": false_reassurance,
        "missed_cover": missed_cover,
        "oop_cases": len(oop_err),
        "oop_mae_inr": round(sum(oop_err) / len(oop_err), 2) if oop_err else None,
        "oop_within_inr_1000": round(within_1000 / len(oop_err), 4) if oop_err else None,
        "verdict_mistakes": mistakes,
    }


# ---------------------------------------------------------------- 5. explanations
def eval_explanations(g: dict, ex: dict, segs, pid: int) -> dict:
    p = _policy_ns(pid, ex["values"], g["insurer"], segs, ex["clause_map"])
    codes = {s.code for s in segs}
    governing = set(g["rule_clauses"].values())
    n = valid = correct = cited = passed = 0
    wrong: list[dict] = []
    for proc in ("knee_replacement", "cataract", "hernia_repair", "appendectomy"):
        out = recommend(p, _hospitals(), {"procedure": proc, "admission": "2028-09-01", "age": 63})
        for item in out["results"]:
            n += 1
            text = item["explanation"]
            ok, _ = explain.validate(text, codes, explain.allowed_numbers(item))
            passed += ok
            for c in M.cited_codes(text):
                cited += 1
                valid += c in codes
                correct += c in governing
                if c not in governing and len(wrong) < 10:
                    wrong.append({"procedure": proc, "hospital": item["id"], "cited": c})
    return {
        "explanations": n,
        "citations": cited,
        "citation_validity": round(valid / cited, 4) if cited else None,
        "citation_correctness": round(correct / cited, 4) if cited else None,
        "validator_pass_rate": round(passed / n, 4) if n else None,
        "incorrect_citations": wrong,
    }


# ---------------------------------------------------------------- report
def run(gold_dir: Path) -> dict:
    s = get_settings()
    llm_status.reset()
    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "config": {
            "llm": s.use_llm,
            "llm_model": s.llm_model if s.use_llm else None,
            "dense_backend": s.dense_backend,
            "top_k": s.top_k,
            "rrf_k": s.rrf_k,
        },
        "policies": {},
    }
    all_pred, all_gold = set(), set()
    for i, g in enumerate(load_gold(gold_dir)):
        t0 = time.perf_counter()
        pages = ingest.read_pdf(pdf_bytes(g))
        segs = ingest.segment(pages)
        ex = extract.extract(segs, "\n".join(p.text for p in pages))
        t_extract = time.perf_counter() - t0
        index = retrieval.HybridIndex([retrieval.Doc(j, x.code, x.title, x.page, x.text) for j, x in enumerate(segs)])
        all_pred |= {(g["id"], *f) for f in M.facts(ex["values"], ex["evidence"])}
        all_gold |= {(g["id"], *f) for f in M.facts(g["coverage"])}
        report["policies"][g["id"]] = {
            "description": g.get("description", ""),
            "pages": len(pages),
            "clauses": len(segs),
            "extraction_method": ex["method"],
            "extraction_seconds": round(t_extract, 3),
            "extraction": eval_extraction(g, ex),
            "retrieval": eval_retrieval(g, index),
            "rule_evidence": eval_rule_evidence(g, index),
            "decisions": eval_decisions(g, ex),
            "explanations": eval_explanations(g, ex, segs, pid=-(i + 1)),
        }
    pol = report["policies"].values()
    report["overall"] = {
        "extraction_micro": M.prf(all_pred, all_gold),
        "retrieval": {
            name: {m: M.mean([p["retrieval"][name][m] for p in pol]) for m in ("hit@1", "recall@4", "mrr", "ndcg@4")}
            for name, _, _ in RETRIEVAL_VARIANTS
        },
        "rule_evidence_hit_rate": M.mean([p["rule_evidence"]["hit_rate"] for p in pol]),
        "decision_verdict_accuracy": M.mean([p["decisions"]["verdict_accuracy"] or 0 for p in pol]),
        "false_reassurance": sum(p["decisions"]["false_reassurance"] for p in pol),
        "citation_correctness": M.mean([p["explanations"]["citation_correctness"] or 0 for p in pol]),
    }
    report["llm_status"] = llm_status.snapshot()
    return report


def to_markdown(r: dict) -> str:
    o, c = r["overall"], r["config"]
    em = o["extraction_micro"]
    lines = [
        "# Evaluation report",
        "",
        f"Generated {r['generated_at']}. LLM: {'on (' + c['llm_model'] + ')' if c['llm'] else 'off (rules only)'}; "
        f"dense retrieval: {c['dense_backend']}; k = {c['top_k']}; RRF k = {c['rrf_k']}.",
        "",
        "## Summary",
        "",
        "| Measure | Value |",
        "|---|---|",
        f"| Extraction precision / recall / F1 (micro) | {em['precision']:.3f} / {em['recall']:.3f} / {em['f1']:.3f} "
        f"({em['tp']} correct, {em['fp']} wrong or extra, {em['fn']} missed) |",
        f"| Rule evidence in top-{c['top_k']} | {o['rule_evidence_hit_rate']:.3f} |",
        f"| Decision verdict accuracy (extracted vs gold coverage) | {o['decision_verdict_accuracy']:.3f} |",
        f"| False reassurance (system: covered, gold: not covered) | {o['false_reassurance']} |",
        f"| Explanation citation correctness | {o['citation_correctness']:.3f} |",
        "",
        "## Retrieval ablation (mean over policies)",
        "",
        "| Variant | Hit@1 | Recall@4 | MRR | nDCG@4 |",
        "|---|---|---|---|---|",
    ]
    for name, m in o["retrieval"].items():
        lines.append(f"| {name} | {m['hit@1']:.3f} | {m['recall@4']:.3f} | {m['mrr']:.3f} | {m['ndcg@4']:.3f} |")
    for pid, p in r["policies"].items():
        e, d, x = p["extraction"], p["decisions"], p["explanations"]
        lines += [
            "",
            f"## {pid}",
            "",
            f"{p['description']} {p['pages']} pages, {p['clauses']} clauses, extraction by {p['extraction_method']} "
            f"in {p['extraction_seconds']} s.",
            "",
            f"**Extraction:** P {e['precision']:.3f}, R {e['recall']:.3f}, F1 {e['f1']:.3f}.",
            "",
            "| Field | P | R | F1 |",
            "|---|---|---|---|",
            *[f"| {f} | {v['precision']:.2f} | {v['recall']:.2f} | {v['f1']:.2f} |" for f, v in e["by_field"].items()],
            "",
            "Missed: " + (", ".join(map(str, e["missed"])) or "none") + ".",
            "",
            "Wrong or extra: " + (", ".join(map(str, e["wrong_or_extra"])) or "none") + ".",
            "",
            f"**Decisions:** {d['cases']} cases, verdict accuracy {d['verdict_accuracy']}, false reassurance "
            f"{d['false_reassurance']}, missed cover {d['missed_cover']}, out-of-pocket MAE ₹{d['oop_mae_inr']} "
            f"({d['oop_within_inr_1000']} within ₹1,000).",
            "",
            f"**Explanations:** {x['explanations']} explanations, {x['citations']} citations, validity "
            f"{x['citation_validity']}, correctness {x['citation_correctness']}, validator pass rate "
            f"{x['validator_pass_rate']}.",
            "",
            "**Rule evidence:** "
            + ", ".join(f"{q['rule']} → {q['gold_clause']} (rank {q['rank']})" for q in p["rule_evidence"]["rules"])
            + ".",
        ]
        fails = p["retrieval"]["hybrid + expansion (app)"]["failures"]
        if fails:
            lines += [
                "",
                "Retrieval misses (app setting): "
                + "; ".join(f'"{f["q"]}" wanted {f["relevant"]}, got {f["top4"]}' for f in fails)
                + ".",
            ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gold", type=Path, default=HERE / "gold")
    ap.add_argument("--out", type=Path, default=HERE / "results")
    args = ap.parse_args(argv)
    report = run(args.gold)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (args.out / "report.md").write_text(to_markdown(report), encoding="utf-8")
    print(to_markdown(report).split("## Retrieval ablation")[0])
    print(f"Full report: {args.out / 'report.md'}")
    return report


if __name__ == "__main__":
    main()
