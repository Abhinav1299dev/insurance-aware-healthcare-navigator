# Evaluation

`python -m evaluation.run` (from `backend/`) scores the pipeline against hand-annotated policies in `gold/` and writes
`results/report.md` and `results/report.json`.

| Stage | What is measured |
|---|---|
| Extraction (M2) | Fact-level precision, recall and F1 against the gold coverage, per field, with every miss listed. Values the system filled from a regulatory default (no source clause) are not counted. |
| Retrieval (M4) | Hit@1, Recall@3/4, MRR and nDCG@4 for hand-written questions, as an ablation: hybrid RRF, BM25 only (baseline), dense only, each with and without synonym expansion. |
| Rule evidence | Whether the query issued for each eligibility rule retrieves the clause that governs it within the app's top-k. |
| Decisions (M3) | The decision engine on extracted vs gold coverage over every procedure × 3 dates × 2 ages × hospital. Verdict accuracy, **false reassurance** (system says covered, gold says not: the costly error), missed cover, out-of-pocket error. |
| Explanations (M5) | Citation validity (clause exists), correctness (clause governs the rule), validator pass rate. |

Run with `LLM_ENABLED=off` for the rules-only baseline and with `ANTHROPIC_API_KEY` set for rules + Claude; the report
records which was used, and `llm_status` shows how many Claude calls succeeded.

## Important: the sample gold set is not an accuracy result

`suraksha_sample` and `arogya_sample` are the fictional policies the app ships with. The rule extractor was written
alongside them, so they score 1.0 by construction. They are a **regression gate** (`tests/test_evaluation.py`), not
evidence of accuracy. Report results on real policies only.

## Adding a real policy

1. Put the public policy wording PDF in `gold/pdfs/` (for example an insurer's published Arogya Sanjeevani wording).
2. Create `gold/<id>.json` by copying a sample file and setting `"source": {"pdf": "pdfs/<file>.pdf"}`.
3. Annotate **from the document only, never from the system's output**:
   - `coverage`: only terms the policy states. Leave a field out if the policy is silent. Fractions as decimals
     (`0.1` for 10%), money in rupees, waiting periods in months (`initial_wait_days` in days), procedure ids from
     `app/engine/catalog.py`.
   - `rule_clauses`: the clause code (as the app segments it; check with the "Ask your policy" page) that governs
     each rule.
   - `queries`: 10–15 questions a patient would ask, in their words, with the clause codes that answer them. Write
     the questions before looking at retrieval results.
4. Ideally a second person annotates the same policy independently; disagreements show where the wording is
   ambiguous (report the agreement rate).
5. Do not change the extractor or retrieval to fix a specific gold policy. Keep a few policies aside as a held-out
   test set that you only run once, at the end.
