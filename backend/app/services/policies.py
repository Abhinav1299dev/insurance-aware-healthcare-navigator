"""M2 pipeline: PDF -> pages -> clauses -> coverage record, stored in the database."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Clause, Policy
from app.services import extract, ingest


def process(db: Session, policy: Policy, data: bytes) -> Policy:
    try:
        pages = ingest.read_pdf(data)
        segs = ingest.segment(pages)
        full = "\n".join(p.text for p in pages)
        if not segs or len(full.strip()) < 200:
            raise ValueError("No readable text found. If this is a scanned PDF, install Tesseract OCR.")
        ex = extract.extract(segs, full)
        policy.clauses.clear()
        for s in segs:
            policy.clauses.append(Clause(code=s.code, title=s.title, page=s.page, text=s.text,
                                         category=extract.categorise(s)))
        vals = ex["values"]
        policy.coverage = vals
        policy.confidence = {**ex["confidence"], "_evidence": ex["evidence"], "_clause_map": ex["clause_map"]}
        policy.extracted_by = ex["method"]
        policy.insurer = vals.get("insurer") or policy.insurer
        if vals.get("plan_name"):
            policy.name = vals["plan_name"]
        policy.pages = len(pages)
        policy.ocr_pages = sum(p.ocr for p in pages)
        policy.status, policy.error = "processed", None
    except Exception as e:
        policy.status, policy.error = "failed", str(e)
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return policy
