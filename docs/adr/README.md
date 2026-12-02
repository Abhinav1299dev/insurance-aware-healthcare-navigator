# Architecture decision records

Short records of the significant design choices. Each one gives the context, the decision and its consequences,
including what was given up. A new decision gets the next number. A superseded decision is marked as superseded,
not deleted.

| # | Decision |
|---|---|
| [0001](0001-deterministic-eligibility.md) | Coverage decisions are deterministic rules, never an LLM |
| [0002](0002-hybrid-retrieval-without-vector-db.md) | Hybrid BM25 + dense retrieval in memory, with no vector database |
| [0003](0003-own-pipeline-no-rag-framework.md) | Our own RAG pipeline instead of LangChain or LlamaIndex |
| [0004](0004-ranker-synthetic-labels.md) | LightGBM LambdaRank on synthetic labels, with SHAP explanations |
| [0005](0005-llm-optional-and-validated.md) | Claude is optional, and its output is validated before use |
| [0006](0006-database-and-migrations.md) | SQLite for development, PostgreSQL in deployment, Alembic migrations |
| [0007](0007-security-baseline.md) | Security baseline for a single-instance deployment |
