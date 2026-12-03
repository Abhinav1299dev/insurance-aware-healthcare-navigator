"""M4: hybrid clause retrieval.

A sparse BM25 ranking and a dense ranking are fused with Reciprocal Rank
Fusion, score(d) = sum_r 1 / (k + rank_r(d)), k = 60, and the top 4 clauses
are returned. The dense side uses either a MiniLM sentence-embedding model
(fastembed, ONNX) or, offline, latent semantic analysis (TF-IDF + SVD)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import get_settings

log = logging.getLogger(__name__)
_TOKEN = re.compile(r"[a-z0-9]+")
STOP = set(
    [
        "the",
        "a",
        "an",
        "of",
        "and",
        "or",
        "to",
        "in",
        "for",
        "on",
        "by",
        "is",
        "are",
        "be",
        "any",
        "shall",
        "this",
        "that",
        "with",
        "as",
        "at",
        "from",
        "such",
        "which",
        "will",
        "under",
        "all",
        "per",
        "its",
        "it",
        "if",
        "not",
        "no",
    ]
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in STOP]


@dataclass
class Doc:
    id: int
    code: str
    title: str
    page: int
    text: str


class _Dense:
    """Interface for the dense side of hybrid retrieval."""

    def fit(self, texts: list[str]) -> None:
        raise NotImplementedError

    def scores(self, query: str) -> np.ndarray:
        raise NotImplementedError


class LSADense(_Dense):
    def fit(self, texts):
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        X = self.vec.fit_transform(texts)
        n = max(1, min(64, X.shape[0] - 1, X.shape[1] - 1))
        self.svd = TruncatedSVD(n_components=n, random_state=0) if n > 1 else None
        Z = self.svd.fit_transform(X) if self.svd else X.toarray()
        self.Z = Z / (np.linalg.norm(Z, axis=1, keepdims=True) + 1e-9)

    def scores(self, query):
        q = self.vec.transform([query])
        q = self.svd.transform(q) if self.svd else q.toarray()
        q = q / (np.linalg.norm(q) + 1e-9)
        return (self.Z @ q.T).ravel()


class EmbedDense(_Dense):
    _model = None

    def fit(self, texts):
        from fastembed import TextEmbedding

        if EmbedDense._model is None:
            EmbedDense._model = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2")
        self.Z = np.array(list(EmbedDense._model.embed(texts)))
        self.Z /= np.linalg.norm(self.Z, axis=1, keepdims=True) + 1e-9

    def scores(self, query):
        q = np.array(list(EmbedDense._model.embed([query])))[0]
        return self.Z @ (q / (np.linalg.norm(q) + 1e-9))


def expand(query: str) -> str:
    """Add the catalogue's synonyms for any procedure named in the query
    (policies say "joint replacement" where patients say "knee replacement")."""
    from app.engine.catalog import PROCEDURES

    q = query.lower()
    extra = []
    for meta in PROCEDURES.values():
        names = meta["keywords"] + [meta["label"].lower()]
        if any(n in q for n in names) or any(
            w in q.split() for n in meta["keywords"] for w in n.split()[:1] if len(w) > 4
        ):
            extra += [n for n in meta["keywords"] if n not in q]
    return query + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


class HybridIndex:
    def __init__(self, docs: list[Doc]):
        self.docs = docs
        corpus = [f"{d.title} {d.title} {d.text}" for d in docs]
        self.bm25 = BM25Okapi([tokenize(c) for c in corpus] or [[""]])
        backend = get_settings().dense_backend
        self.dense: _Dense
        try:
            self.dense = EmbedDense() if backend == "fastembed" else LSADense()
            self.dense.fit(corpus)
            self.dense_name = "minilm" if backend == "fastembed" else "lsa"
        except Exception as e:  # model download blocked, etc.
            log.warning("dense backend %s unavailable (%s); using LSA", backend, e)
            self.dense = LSADense()
            self.dense.fit(corpus)
            self.dense_name = "lsa"

    def search(self, query: str, k: int | None = None, mode: str = "hybrid", expand_query: bool = True) -> list[dict]:
        """Top-k clauses. `mode` and `expand_query` exist for ablation studies (evaluation/);
        the application always uses the defaults: hybrid RRF with synonym expansion."""
        s = get_settings()
        if mode not in ("hybrid", "bm25", "dense"):
            raise ValueError(f"unknown retrieval mode: {mode}")
        if expand_query:
            query = expand(query)
        k = k or s.top_k
        if not self.docs:
            return []
        sparse = self.bm25.get_scores(tokenize(query))
        dense = self.dense.scores(query)
        rs = {i: r for r, i in enumerate(np.argsort(-sparse, kind="stable"), 1)}
        rd = {i: r for r, i in enumerate(np.argsort(-dense, kind="stable"), 1)}
        use_sparse, use_dense = mode in ("hybrid", "bm25"), mode in ("hybrid", "dense")
        fused = {
            i: (1 / (s.rrf_k + rs[i]) if use_sparse else 0.0) + (1 / (s.rrf_k + rd[i]) if use_dense else 0.0)
            for i in range(len(self.docs))
        }
        top = sorted(fused, key=fused.get, reverse=True)[:k]
        return [
            {
                "code": self.docs[i].code,
                "title": self.docs[i].title,
                "page": self.docs[i].page,
                "text": self.docs[i].text,
                "score": round(fused[i], 5),
                "bm25_rank": rs[i],
                "dense_rank": rd[i],
            }
            for i in top
        ]


_cache: dict[tuple[int, int], HybridIndex] = {}


def index_for(policy) -> HybridIndex:
    key = (policy.id, len(policy.clauses))
    if key not in _cache:
        _cache[key] = HybridIndex([Doc(c.id, c.code, c.title, c.page, c.text) for c in policy.clauses])
    return _cache[key]


RULE_QUERIES = {
    "initial_waiting_period": "initial waiting period first days from policy commencement accident",
    "specific_waiting_period": "specific waiting period months continuous coverage {proc}",
    "ped_waiting_period": "pre-existing disease waiting period months declared",
    "permanent_exclusion": "permanent exclusions not covered {proc}",
    "network_cashless": "cashless facility network provider reimbursement non-network hospital",
    "sum_insured_available": "sum insured policy period floater",
    "room_rent": "room rent limit per day proportionate deduction associated medical expenses",
    "copay": "co-payment percentage admissible claim age",
    "sub_limit": "sub-limit maximum amount {proc}",
    "deductible": "deductible amount per claim",
}


def query_for(rule: str, proc_label: str) -> str:
    return RULE_QUERIES.get(rule, rule.replace("_", " ")).format(proc=proc_label)
