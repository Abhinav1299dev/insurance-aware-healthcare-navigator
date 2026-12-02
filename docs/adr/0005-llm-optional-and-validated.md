# 0005: Claude is optional, and its output is validated before use

**Status:** accepted

**Context.** An LLM improves extraction from unusual wording and makes explanations easier to read. However, it can
hallucinate numbers or citations, and API calls can fail or be unavailable.

**Decision.** Both LLM steps are optional (`LLM_ENABLED`, `ANTHROPIC_API_KEY`).
- Extraction uses structured output. Each value from the LLM is merged with the rule extractor's value and checked
  against the cited clause (the whole number must match).
- An explanation is accepted only if every clause it cites was in the evidence and every rupee figure in it was
  computed by the estimator. Otherwise the template text is used.
- Outcomes are counted and shown at `/api/admin/llm`.

**Consequences.** The app works fully offline, and the LLM can only add information, never silently corrupt it.
Failures are visible instead of looking as if the LLM was switched off. The cost is that the validator rejects some
correct paraphrases.
