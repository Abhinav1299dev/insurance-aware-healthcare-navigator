# 0003: Our own RAG pipeline instead of LangChain or LlamaIndex

**Status:** accepted (the synopsis had listed LangChain and LlamaIndex as candidates)

**Context.** The pipeline is short: segment clauses, index them, retrieve, validate. The project's claims depend on
showing exactly what was retrieved, why it was retrieved, and what the model was given.

**Decision.** Implement the steps directly (`ingest`, `retrieval`, `extract`, `explain`) using the Anthropic SDK.

**Consequences.** Every step can be seen, tested and explained in a review. There are fewer dependencies and no
churn from framework versions. The cost is that anything a framework would provide for free, such as connectors or
tracing, has to be written by hand if it is needed.
