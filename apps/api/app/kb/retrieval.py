import re

from app.kb.models import KBChunk, RetrievedPassage
from app.kb.stores import DocumentStore, Embedder, VectorStore

_WORD_RE = re.compile(r"[a-z0-9]+")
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
    if tok == "worldwide":
        return "world"
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith(("ss", "us")):
        return tok[:-1]
    return tok


def _content_tokens(text: str) -> set[str]:
    preserved = re.sub(r"\bWHO\b", "whoorg", text)
    normalized = preserved.lower().replace("pm2.5", "pm25").replace("pm 2.5", "pm25")
    return {
        _normalize_token(t)
        for t in _WORD_RE.findall(normalized)
        if len(t) >= 2 and t not in _STOPWORDS
    }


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
        self.doc_store = doc_store
        self.vector_store = vector_store
        self.embedder = embedder
        self.min_vector_sim = min_vector_sim
        self.min_keyword_hits = min_keyword_hits

    def retrieve(
        self, query: str, *, lang: str = "en", top_k: int = 6
    ) -> list[RetrievedPassage]:
        """Retrieve approved passages; return [] if nothing passes the relevance gate."""
        approved = self.doc_store.list_approved_chunks(lang=lang)
        if not approved:
            return []

        by_id: dict[str, KBChunk] = {ch.id: ch for ch in approved}
        q_tokens = _content_tokens(query)
        if not q_tokens:
            return []

        # 1. Keyword scoring
        kw_scores: dict[str, float] = {}
        kw_hits: dict[str, int] = {}
        for ch in approved:
            c_tokens = _content_tokens(f"{ch.source} {ch.title} {ch.text}")
            overlap = q_tokens & c_tokens
            if overlap:
                kw_hits[ch.id] = len(overlap)
                kw_scores[ch.id] = len(overlap) / len(q_tokens)

        kw_ranked = sorted(kw_scores.items(), key=lambda x: x[1], reverse=True)

        # 2. Vector scoring
        q_emb = self.embedder.embed(query)
        vec_ranked = self.vector_store.search(
            q_emb, candidate_ids=set(by_id.keys()), top_k=len(approved)
        )
        vec_scores = dict(vec_ranked)

        # 3. Reciprocal Rank Fusion (k=60)
        rrf: dict[str, float] = {}
        for rank, (cid, _) in enumerate(kw_ranked, start=1):
            rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (60 + rank)
        for rank, (cid, sim) in enumerate(vec_ranked, start=1):
            if sim > 0:
                rrf[cid] = rrf.get(cid, 0.0) + 1.0 / (60 + rank)

        # 4. Relevance gate: require >= required_hits OR strong vector similarity
        required_hits = min(self.min_keyword_hits, len(q_tokens))
        results: list[RetrievedPassage] = []
        for cid, rrf_score in sorted(rrf.items(), key=lambda x: x[1], reverse=True):
            if kw_hits.get(cid, 0) < required_hits and vec_scores.get(cid, 0.0) < 0.45:
                continue
            if (
                vec_scores.get(cid, 0.0) < self.min_vector_sim
                and kw_hits.get(cid, 0) < required_hits
            ):
                continue
            results.append(
                RetrievedPassage(chunk=by_id[cid], score=round(rrf_score, 5))
            )
            if len(results) >= top_k:
                break

        return results
