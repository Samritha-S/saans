"""Hybrid keyword and vector retrieval with Reciprocal Rank Fusion (RRF) and relevance gate."""

import re

from app.kb.models import KBChunk, RetrievedPassage
from app.kb.stores import DocumentStore, Embedder, VectorStore

_WORD_RE = re.compile(r"[a-z0-9]+")
MIN_TOKEN_LEN = 2
PLURAL_MIN_LEN = 3
RRF_K = 60
STRONG_VECTOR_SIM = 0.45

_STOPWORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "is",
        "are",
        "what",
        "how",
        "why",
        "when",
        "where",
        "can",
        "does",
        "do",
        "in",
        "on",
        "of",
        "to",
        "for",
        "and",
        "or",
        "with",
        "my",
        "me",
        "i",
        "it",
        "this",
        "that",
        "should",
        "could",
        "would",
        "will",
        "tell",
        "explain",
        "about",
        "please",
        "who",
        "which",
        "last",
        "give",
        "best",
        "make",
    }
)


def _normalize_token(tok: str) -> str:
    """Normalize common plural and domain variants."""
    if tok == "worldwide":
        return "world"
    if len(tok) > PLURAL_MIN_LEN and tok.endswith("s") and not tok.endswith(("ss", "us")):
        return tok[:-1]
    return tok


def _content_tokens(text: str) -> set[str]:
    """Extract normalized non-stopword alphanumeric tokens from text."""
    preserved = re.sub(r"\bWHO\b", "whoorg", text)
    normalized = preserved.lower().replace("pm2.5", "pm25").replace("pm 2.5", "pm25")
    return {
        _normalize_token(t)
        for t in _WORD_RE.findall(normalized)
        if len(t) >= MIN_TOKEN_LEN and t not in _STOPWORDS
    }


def _score_keyword_matches(
    approved: list[KBChunk], q_tokens: set[str]
) -> tuple[list[tuple[str, float]], dict[str, int]]:
    """Compute keyword overlap scores and hit counts across approved chunks."""
    kw_scores: dict[str, float] = {}
    kw_hits: dict[str, int] = {}
    for ch in approved:
        c_tokens = _content_tokens(f"{ch.source} {ch.title} {ch.text}")
        overlap = q_tokens & c_tokens
        if overlap:
            kw_hits[ch.id] = len(overlap)
            kw_scores[ch.id] = len(overlap) / len(q_tokens)
    kw_ranked = sorted(kw_scores.items(), key=lambda x: x[1], reverse=True)
    return kw_ranked, kw_hits


def _fuse_rankings(
    kw_ranked: list[tuple[str, float]],
    vec_ranked: list[tuple[str, float]],
) -> list[tuple[str, float]]:
    """Combine keyword and vector rankings using Reciprocal Rank Fusion (k=60)."""
    rrf: dict[str, float] = {}
    for rank, (cid, _) in enumerate(kw_ranked, start=1):
        rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (RRF_K + rank)
    for rank, (cid, sim) in enumerate(vec_ranked, start=1):
        if sim > 0:
            rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (RRF_K + rank)
    return sorted(rrf.items(), key=lambda x: x[1], reverse=True)


class HybridRetriever:
    """Hybrid keyword + vector retrieval with RRF fusion and relevance threshold."""

    def __init__(
        self,
        doc_store: DocumentStore,
        vector_store: VectorStore,
        embedder: Embedder,
        *,
        min_vector_sim: float = 0.08,
        min_keyword_hits: int = 2,
    ) -> None:
        """Initialize retriever with document store, vector store, and embedder."""
        self.doc_store = doc_store
        self.vector_store = vector_store
        self.embedder = embedder
        self.min_vector_sim = min_vector_sim
        self.min_keyword_hits = min_keyword_hits

    def _passes_relevance_gate(
        self,
        cid: str,
        *,
        required_hits: int,
        kw_hits: dict[str, int],
        vec_scores: dict[str, float],
    ) -> bool:
        """Return True if a candidate chunk meets keyword overlap or vector similarity gates."""
        hits = kw_hits.get(cid, 0)
        sim = vec_scores.get(cid, 0.0)
        if hits < required_hits and sim < STRONG_VECTOR_SIM:
            return False
        return not (sim < self.min_vector_sim and hits < required_hits)

    def retrieve(self, query: str, *, lang: str = "en", top_k: int = 6) -> list[RetrievedPassage]:
        """Retrieve approved passages; return [] if nothing passes the relevance gate."""
        approved = self.doc_store.list_approved_chunks(lang=lang)
        q_tokens = _content_tokens(query)
        if not approved or not q_tokens:
            return []

        by_id: dict[str, KBChunk] = {ch.id: ch for ch in approved}
        kw_ranked, kw_hits = _score_keyword_matches(approved, q_tokens)
        vec_ranked = self.vector_store.search(
            self.embedder.embed(query), candidate_ids=set(by_id.keys()), top_k=len(approved)
        )
        vec_scores = dict(vec_ranked)
        required_hits = min(self.min_keyword_hits, len(q_tokens))

        results: list[RetrievedPassage] = []
        for cid, rrf_score in _fuse_rankings(kw_ranked, vec_ranked):
            if not self._passes_relevance_gate(
                cid,
                required_hits=required_hits,
                kw_hits=kw_hits,
                vec_scores=vec_scores,
            ):
                continue
            results.append(RetrievedPassage(chunk=by_id[cid], score=round(rrf_score, 5)))
            if len(results) >= top_k:
                break
        return results
