"""M2, step 2: turn policy clauses into a structured coverage record.

Two extractors share one output schema:
  * a rule extractor (regular expressions over categorised clauses), always run;
  * an LLM extractor (Claude, structured output), run when an Anthropic
    credential is configured. Its values are validated against the clause
    text and merged with the rule output; agreement raises confidence.
Every field carries a confidence score and the clause it came from."""

from __future__ import annotations

import logging
import re
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.config import get_settings
from app.engine.catalog import PROCEDURES
from app.engine.decision import INITIAL_WAIT_DAYS, PED_WAIT_MAX_MONTHS
from app.services import llm_status
from app.services.ingest import Segment

log = logging.getLogger(__name__)

CATEGORY_RULES = [
    ("exclusion", r"\bexcl|exclusion"),
    ("ped", r"pre-?existing"),
    ("specific", r"specific waiting|specified disease|named ailment"),
    ("initial", r"initial waiting|first \d+ days|cooling"),
    ("copay", r"co-?pay"),
    ("deductible", r"deductible"),
    ("sublimit", r"sub-?limit|capping|limit per"),
    ("room", r"room rent|icu charges|accommodation"),
    ("network", r"cashless|network provider"),
    ("si", r"sum insured"),
    ("schedule", r"schedule|policy details|policyholder"),
]

MONEY = r"(?:INR|Rs\.?|₹)\s?([0-9][0-9,]*(?:\.\d+)?)\s*(lakh|lac|crore)?"


def categorise(seg: Segment, strength: bool = False):
    """Category from the heading; falls back to the opening text (weaker)."""
    head = seg.title.lower()
    res = ("general", 0)
    if seg.code.lower().startswith("excl"):
        res = ("exclusion", 2)
    else:
        for cat, pat in CATEGORY_RULES:
            if re.search(pat, head):
                res = (cat, 2)
                break
        else:
            if not re.search(r"definition|preamble|contents|grievance", head):
                body = seg.text.lower()[:200]
                for cat, pat in CATEGORY_RULES:
                    if re.search(pat, body):
                        res = (cat, 1)
                        break
    return res if strength else res[0]


def parse_money(num: str, unit: str | None = None) -> int:
    v = float(num.replace(",", ""))
    if unit:
        v *= 100000 if unit.lower() in ("lakh", "lac") else 10000000
    return int(round(v))


def parse_date(s: str) -> date | None:
    s = s.strip().rstrip(".")
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%d-%b-%Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _procs_in(text: str) -> list[str]:
    t = text.lower()
    return [p for p, meta in PROCEDURES.items() if any(k in t for k in meta["keywords"])]


class Field_:
    def __init__(self):
        self.values: dict[str, object] = {}
        self.conf: dict[str, float] = {}
        self.src: dict[str, str] = {}

    def set(self, key, value, conf, code):
        if value is None or key in self.values:
            return
        self.values[key], self.conf[key], self.src[key] = value, conf, code


def rule_extract(segs: list[Segment], full_text: str) -> dict:
    f = Field_()
    by_cat: dict[str, list[Segment]] = {}
    for s in sorted(segs, key=lambda x: -categorise(x, True)[1]):  # heading matches first
        by_cat.setdefault(categorise(s), []).append(s)

    def first(cat):
        return (by_cat.get(cat) or [None])[0]

    # schedule fields: search whole document
    m = re.search(r"(?:Insurer|Insurance Company)\s*[:\-]\s*(.+)", full_text)
    if m:
        f.set("insurer", m.group(1).strip(), 0.9, "Schedule")
    m = re.search(r"(?:Plan|Product) Name\s*[:\-]\s*(.+)", full_text)
    if m:
        f.set("plan_name", m.group(1).strip(), 0.9, "Schedule")
    m = re.search(
        r"(?:Policy (?:Start|Commencement)|First Inception|Period of Insurance from)[^:\n]*[:\-]\s*([^\n]+)", full_text
    )
    if m:
        d = parse_date(m.group(1).split(" to ")[0])
        f.set("policy_start", d.isoformat() if d else None, 0.85, "Schedule")

    if s := first("si"):
        m = re.search(MONEY, s.text)
        if m:
            f.set("sum_insured", parse_money(m.group(1), m.group(2)), 0.92, s.code)
    if s := first("room"):
        pcts = re.findall(r"(\d+(?:\.\d+)?)\s?%\s+of\s+(?:the\s+)?Sum Insured", s.text, re.I)
        if pcts:
            f.set("room_rent_pct", float(pcts[0]) / 100, 0.9, s.code)
        if len(pcts) > 1:
            f.set("icu_pct", float(pcts[1]) / 100, 0.85, s.code)
        m = re.search(MONEY + r"\s*per day", s.text, re.I)
        if m and "room_rent_pct" not in f.values:
            f.set("room_rent_cap", parse_money(m.group(1), m.group(2)), 0.85, s.code)
    if s := first("copay"):
        m = re.search(r"(\d+(?:\.\d+)?)\s?%", s.text)
        if m:
            f.set("copay_pct", float(m.group(1)) / 100, 0.9, s.code)
        m = re.search(r"(?:above|over|exceeding|more than)\s+(\d{2})\s+years", s.text, re.I)
        f.set("copay_min_age", int(m.group(1)) if m else None, 0.85, s.code)
    if s := first("deductible"):
        m = re.search(MONEY, s.text)
        if m:
            f.set("deductible", parse_money(m.group(1), m.group(2)), 0.85, s.code)
    if s := first("initial"):
        m = re.search(r"(\d+)\s+days", s.text)
        if m:
            f.set("initial_wait_days", int(m.group(1)), 0.9, s.code)
    if s := first("ped"):
        m = re.search(r"(\d+)\s+months", s.text) or re.search(r"(\d+)\s+years", s.text)
        if m:
            months = int(m.group(1)) * (12 if "year" in m.group(0) else 1)
            f.set("ped_wait_months", months, 0.9, s.code)
    if s := first("specific"):
        waits: dict[str, int] = {}
        for sent in re.split(r"(?<=[.;:])\s+(?=[A-Z(])", s.text):
            m = re.search(r"(\d+)\s+(months|years)", sent)
            if m:
                months = int(m.group(1)) * (12 if m.group(2) == "years" else 1)
                for p in _procs_in(sent):
                    waits.setdefault(p, months)
        if waits:
            f.set("specific_waits", waits, 0.82, s.code)
    excl: list[str] = []
    excl_code = None
    for s in by_cat.get("exclusion", []):
        items = re.split(r"(?<=[.;])\s+|\(\w{1,5}\)\s|\bExcl\s?\d+\s*[:.-]?\s", s.title + ". " + s.text)
        for it in items:
            head = re.split(r"\bunless\b|\bexcept\b|\bother than\b", it, flags=re.I)[0]
            found = [p for p in _procs_in(head) if p not in excl]
            if found:
                excl += found
                excl_code = excl_code or s.code
    if excl:
        f.set("exclusions", excl, 0.8, excl_code)
    if s := first("sublimit"):
        subs: dict[str, int] = {}
        for sent in re.split(r"(?<=[.;])\s+", s.text):
            m = re.search(MONEY, sent)
            if m:
                for p in _procs_in(sent):
                    subs.setdefault(p, parse_money(m.group(1), m.group(2)))
        if subs:
            f.set("sub_limits", subs, 0.82, s.code)

    defaults = {
        "deductible": 0,
        "copay_pct": 0.0,
        "copay_min_age": None,
        "initial_wait_days": INITIAL_WAIT_DAYS,
        "ped_wait_months": PED_WAIT_MAX_MONTHS,
        "specific_waits": {},
        "exclusions": [],
        "sub_limits": {},
    }
    for k, v in defaults.items():
        if k not in f.values:
            f.values[k], f.conf[k], f.src[k] = v, 0.4, None  # policy silent: regulatory default, low confidence

    clause_map = {cat: (by_cat[cat][0].code) for cat in by_cat}
    return {"values": f.values, "confidence": f.conf, "evidence": f.src, "clause_map": clause_map}


# ------------------------------------------------------------------ LLM path
class LLMCoverage(BaseModel):
    insurer: str | None = Field(None, description="Insurance company name")
    plan_name: str | None = None
    policy_start: str | None = Field(None, description="First policy start date, ISO yyyy-mm-dd")
    sum_insured: int | None = Field(None, description="Sum insured in INR")
    room_rent_pct: float | None = Field(
        None, description="Daily room rent limit as a fraction of sum insured, e.g. 0.01"
    )
    icu_pct: float | None = None
    copay_pct: float | None = Field(None, description="Co-payment fraction, e.g. 0.1")
    copay_min_age: int | None = Field(None, description="Age above which co-payment applies, if age-based")
    deductible: int | None = None
    initial_wait_days: int | None = None
    ped_wait_months: int | None = None
    specific_waits: dict[str, int] = Field(default_factory=dict, description="procedure id -> months")
    exclusions: list[str] = Field(default_factory=list, description="excluded procedure ids")
    sub_limits: dict[str, int] = Field(default_factory=dict, description="procedure id -> INR cap")
    evidence: dict[str, str] = Field(default_factory=dict, description="field name -> clause code it came from")


SYSTEM = (
    "You extract structured coverage terms from Indian health insurance policy wordings. "
    "Use only what the clauses state. Leave a field null when the policy does not state it. "
    "Procedure ids must come from this list: {procs}. For every field you fill, record the clause "
    "code it came from in `evidence`."
)


def llm_extract(segs: list[Segment]) -> dict | None:
    s = get_settings()
    if not s.use_llm:
        return None
    try:
        import anthropic

        client = anthropic.Anthropic()
        clauses = "\n\n".join(f"[{x.code}] (page {x.page}) {x.title}\n{x.text}" for x in segs)
        resp = client.beta.messages.parse(
            model=s.llm_model,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "medium"},
            system=SYSTEM.format(procs=", ".join(PROCEDURES)),
            messages=[{"role": "user", "content": f"Policy clauses:\n\n{clauses}"}],
            output_format=LLMCoverage,
        )
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            llm_status.record("extract", "failed", f"no structured output (stop_reason={resp.stop_reason})")
            log.warning("LLM extraction returned no structured output (stop_reason=%s)", resp.stop_reason)
            return None
        llm_status.record("extract", "ok")
        return resp.parsed_output.model_dump()
    except Exception as e:  # network, auth or validation problems fall back to rules
        llm_status.record("extract", "failed", f"{type(e).__name__}: {e}")
        log.warning("LLM extraction failed, using rule extractor: %s: %s", type(e).__name__, e)
        return None


_NUM = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|crores?)?", re.I)


def _numbers_in(text: str) -> set[float]:
    """Every number stated in the text, with lakh/crore units expanded."""
    out: set[float] = set()
    for num, unit in _NUM.findall(text):
        v = float(num.replace(",", ""))
        if unit:
            v *= 10_000_000 if unit.lower().startswith("crore") else 100_000
        out.add(v)
    return out


def _supported(value, code: str | None, segs: list[Segment]) -> bool:
    """Grounding check: a numeric value must be stated in the cited clause.

    Numbers are compared as whole numbers, never as substrings. Accepted forms:
    the value itself, a fraction written as a percentage (0.1 -> 10%), and
    months written as years (36 -> 3 years). Dict values (waiting periods,
    sub-limits) must each be supported."""
    if code is None:
        return False
    seg = next((x for x in segs if x.code == code), None)
    if seg is None:
        return False
    if isinstance(value, dict):
        return all(_supported(v, code, segs) for v in value.values())
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        nums = _numbers_in(seg.text)
        cands = {float(value)}
        if 0 < value < 1:
            cands.add(round(value * 100, 6))
        if value % 12 == 0 and re.search(r"\byears?\b", seg.text, re.I):
            cands.add(value / 12)
        return any(abs(c - n) < 1e-6 for c in cands for n in nums)
    return True


def extract(segs: list[Segment], full_text: str) -> dict:
    rules = rule_extract(segs, full_text)
    out = {
        "values": dict(rules["values"]),
        "confidence": dict(rules["confidence"]),
        "evidence": dict(rules["evidence"]),
        "clause_map": rules["clause_map"],
        "method": "rules",
    }
    llm = llm_extract(segs)
    if llm is None and get_settings().use_llm:
        out["method"] = "rules (LLM failed)"
    if llm:
        out["method"] = "llm+rules"
        ev = llm.pop("evidence", {}) or {}
        for k, v in llm.items():
            if v in (None, {}, []):
                continue
            rv = rules["values"].get(k)
            if rv == v:
                out["confidence"][k] = min(0.99, rules["confidence"].get(k, 0.5) + 0.07)
            elif rv in (None, {}, []) or rules["confidence"].get(k, 0) < 0.5:
                ok = _supported(v, ev.get(k), segs)
                out["values"][k], out["evidence"][k] = v, ev.get(k)
                out["confidence"][k] = 0.85 if ok else 0.6
            else:  # disagreement: keep rule value, flag for review
                out["confidence"][k] = min(out["confidence"][k], 0.55)
    return out
