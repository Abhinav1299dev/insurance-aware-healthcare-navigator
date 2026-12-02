# 0002: Hybrid BM25 + dense retrieval in memory, with no vector database

**Status:** accepted (the synopsis had planned FAISS or Pinecone)

**Context.** Retrieval runs within a single policy, so it searches tens of clauses, not millions of documents.
Policy wording mixes exact terms ("co-payment", "Annexure I"), which keyword search handles well, with paraphrase,
which needs semantic matching.

**Decision.** Each policy gets an in-memory index. It combines BM25 with a dense ranking (LSA offline, or MiniLM
through fastembed) using reciprocal rank fusion (k = 60), and expands queries with procedure synonyms. It returns
the top 4 clauses.

**Consequences.** There is no extra service to run or secure, and indexing a policy takes milliseconds. At this
scale a vector database would add nothing. It becomes worthwhile only for search across many policies in a large
corpus. The evaluation's ablation (hybrid vs BM25 vs dense, each with and without expansion) quantifies the choice.
That evaluation also shows a known weakness with the offline LSA backend: paraphrased questions such as
"senior citizens" vs "above 60 years".
