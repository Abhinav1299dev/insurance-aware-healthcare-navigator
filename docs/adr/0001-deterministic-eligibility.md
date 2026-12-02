# 0001: Coverage decisions are deterministic rules, never an LLM

**Status:** accepted

**Context.** Whether a treatment is covered (waiting periods, exclusions, sum insured) and what the patient pays
(room-rent proration, sub-limit, deductible, co-pay) decides real money. An LLM can state wrong numbers fluently.
The medical RAG papers in the survey (P1–P3) evaluate answer accuracy, not whether the rules were followed.

**Decision.** `engine/decision.py` implements eligibility and the cost estimate (report Eqs. 7.3–7.7) as pure
functions over a structured `Coverage` record. The LLM never decides coverage. It may only help fill in `Coverage`
(validated as described in ADR 0005) and rephrase explanations of decisions that have already been made.

**Consequences.** Decisions are reproducible, testable and auditable, because every rule result carries the clause
it rests on. Errors can come only from extraction, and the evaluation measures that directly by comparing decision
accuracy on extracted coverage against gold coverage. The cost is that policy features outside the rule set (for
example zone-based co-pay or a restoration benefit) are not modelled until someone writes a rule for them.
