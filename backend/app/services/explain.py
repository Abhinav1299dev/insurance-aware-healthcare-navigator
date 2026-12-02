"""M5: grounded explanation composer with a citation validator.

The template composer always works and only states facts computed by the
rule engine and cost estimator. The LLM composer (Claude) rewrites the same
facts in plainer language; its output is accepted only if every clause it
cites was in the evidence set and every rupee figure it states is one of the
computed figures. Otherwise the template text is returned."""

from __future__ import annotations

import logging
import re

from app.config import get_settings
from app.services import llm_status

log = logging.getLogger(__name__)

FEATURE_TEXT = {
    "cashless": ("cashless network hospital", "no cashless tie-up"),
    "affordability": ("lower out-of-pocket cost", "higher out-of-pocket cost"),
    "proximity": ("closer to you", "farther away"),
    "nabh": ("NABH accreditation", "no NABH accreditation"),
    "volume": ("high case volume for this specialty", "lower case volume for this specialty"),
    "rating": ("better patient rating", "lower patient rating"),
}


def inr(x: float) -> str:
    """Indian digit grouping: 1,23,45,678."""
    n = int(round(x))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = head + "," + tail
    return ("-" if n < 0 else "") + "₹" + s


def _cite(code: str | None) -> str:
    return f" [{code}]" if code else ""


def template(r: dict, proc_label: str, cm: dict) -> str:
    c = r["cost"]
    parts = [f"{r['name']} is ranked #{r['rank']} for {proc_label.lower()}."]
    if r["cashless"]:
        parts.append(
            f"It is in your insurer's network, so the claim can be settled cashless{_cite(cm.get('network'))}."
        )
    else:
        parts.append(
            f"It is not in your insurer's network, so you pay first and claim reimbursement later{_cite(cm.get('network'))}."
        )
    for x in r["rules"]:
        if x["rule"] == "specific_waiting_period":
            parts.append(f"The waiting period for this procedure is complete ({x['reason']}){_cite(x['clause'])}.")
    parts.append(f"The estimated bill is {inr(c['bill'])}.")
    if c["proration_factor"] < 1:
        parts.append(
            f"The {r['room_label'].lower()} room costs {inr(r['room_rent'])} a day, above your limit of "
            f"{inr(r['room_limit'])}, so room-linked charges are paid at {c['proration_factor']:.0%}"
            f"{_cite(cm.get('room'))}."
        )
    if c["after_sub_limit"] < c["after_proration"]:
        parts.append(f"The policy caps this procedure at {inr(c['after_sub_limit'])}{_cite(cm.get('sublimit'))}.")
    if c["after_deductible"] < c["after_sub_limit"]:
        parts.append(
            f"A deductible of {inr(c['after_sub_limit'] - c['after_deductible'])} applies{_cite(cm.get('deductible'))}."
        )
    if c["copay_applied"]:
        parts.append(f"A {c['copay_applied']:.0%} co-payment applies{_cite(cm.get('copay'))}.")
    parts.append(f"The insurer is expected to pay {inr(c['claim'])}, leaving about {inr(c['oop'])} for you.")
    pos = [k for k, v in sorted(r["contrib"].items(), key=lambda kv: -kv[1]) if v > 0.005][:2]
    neg = [k for k, v in sorted(r["contrib"].items(), key=lambda kv: kv[1]) if v < -0.005][:1]
    if pos:
        parts.append("It scores well for " + " and ".join(FEATURE_TEXT[k][0] for k in pos) + ".")
    if neg:
        parts.append("What holds it back: " + FEATURE_TEXT[neg[0]][1] + ".")
    return " ".join(parts)


def allowed_numbers(r: dict) -> set[int]:
    c = r["cost"]
    vals = [
        c["bill"],
        c["after_proration"],
        c["after_sub_limit"],
        c["after_deductible"],
        c["claim"],
        c["oop"],
        r["room_rent"],
        r["room_limit"],
        c["after_sub_limit"] - c["after_deductible"],
        r.get("sum_insured", 0),
    ]
    return {int(round(v)) for v in vals}


def validate(text: str, allowed_codes: set[str], numbers: set[int]) -> tuple[bool, list[str]]:
    problems = []
    for code in re.findall(r"\[([A-Za-z]+-?[\w.]+)\]", text):
        if code not in allowed_codes:
            problems.append(f"cites {code}, which is not in the evidence")
    for m in re.findall(r"(?:₹|Rs\.?\s?|INR\s?)([0-9][0-9,]*)", text):
        v = int(m.replace(",", ""))
        if v not in numbers and not any(abs(v - n) <= 1 for n in numbers):
            problems.append(f"states ₹{m}, which the estimator did not compute")
    if not re.search(r"\[[A-Za-z]+-?[\w.]+\]", text):
        problems.append("no clause citation")
    return not problems, problems


def llm_explain(r: dict, proc_label: str, evidence: list[dict], fallback: str) -> dict:
    s = get_settings()
    codes = {e["code"] for e in evidence} | {x["clause"] for x in r["rules"] if x["clause"]}
    if not s.use_llm:
        return {"text": fallback, "method": "template", "validated": True, "problems": []}
    try:
        import anthropic

        client = anthropic.Anthropic()
        facts = {
            k: r[k]
            for k in (
                "name",
                "rank",
                "verdict",
                "cashless",
                "distance_km",
                "nabh",
                "room_label",
                "room_rent",
                "room_limit",
                "cost",
                "contrib",
            )
        }
        facts["rules"] = r["rules"]
        clauses = "\n".join(f"[{e['code']}] (page {e['page']}) {e['title']}: {e['text'][:700]}" for e in evidence)
        resp = client.beta.messages.create(
            model=s.llm_model,
            max_tokens=2000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low"},
            system=(
                "You explain a hospital recommendation to a patient in India in 4-6 short plain sentences. "
                "Use only the facts and clauses given. Cite clauses as [CODE] using only the codes shown. "
                "Write rupee amounts exactly as given, in Indian format with the ₹ sign. No headings or lists."
            ),
            messages=[{"role": "user", "content": f"Procedure: {proc_label}\nFacts: {facts}\n\nClauses:\n{clauses}"}],
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError("refused")
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        ok, problems = validate(text, codes, allowed_numbers(r))
        if ok:
            llm_status.record("explain", "ok")
            return {"text": text, "method": "llm", "validated": True, "problems": []}
        llm_status.record("explain", "rejected", "; ".join(problems))
        return {"text": fallback, "method": "template (LLM output rejected)", "validated": True, "problems": problems}
    except Exception as e:
        # Details go to the log and the admin console, not to the patient.
        llm_status.record("explain", "failed", f"{type(e).__name__}: {e}")
        log.warning("LLM explanation failed, using template: %s: %s", type(e).__name__, e)
        return {"text": fallback, "method": "template (LLM failed)", "validated": True, "problems": []}
