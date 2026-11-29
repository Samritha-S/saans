"""In-memory document and vector stores and deterministic hashed-token embedder for KB."""

import hashlib
import math
import re
from typing import Protocol

from app.kb.models import KBChunk, KBDocument

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    """Embedding model interface."""

    def embed(self, text: str) -> list[float]:
        """Convert text into a normalized embedding vector."""
        ...


class FakeEmbedder:
    """Deterministic hashed-token embedder for unit and retrieval tests."""

    def __init__(self, dims: int = 128) -> None:
        """Initialize FakeEmbedder with vector dimension count."""
        self.dims = dims

    def embed(self, text: str) -> list[float]:
        """Generate a normalized unigram+bigram hashed embedding vector."""
        vec = [0.0] * self.dims
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec
        features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "big") % self.dims
            sign = 1.0 if (digest[2] & 1) == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


class DocumentStore(Protocol):
    """Interface for KB document and chunk metadata storage."""

    def add_document(self, doc: KBDocument, chunks: list[KBChunk]) -> None:
        """Store a KBDocument and its associated KBChunks."""
        ...

    def get_document(self, doc_id: str) -> KBDocument | None:
        """Retrieve a KBDocument by id."""
        ...

    def list_approved_chunks(self, *, lang: str = "en") -> list[KBChunk]:
        """List all chunks whose document and chunk status are both 'approved'."""
        ...


class VectorStore(Protocol):
    """Interface for vector similarity search over KB chunks."""

    def upsert(self, chunk_id: str, embedding: list[float]) -> None:
        """Insert or update an embedding vector for chunk_id."""
        ...

    def search(
        self, query_embedding: list[float], *, candidate_ids: set[str], top_k: int = 10
    ) -> list[tuple[str, float]]:
        """Return top_k (chunk_id, cosine_similarity) pairs among candidate_ids."""
        ...


class InMemoryDocumentStore:
    """In-memory DocumentStore (Postgres implementation comes after DB is up)."""

    def __init__(self) -> None:
        """Initialize empty document and chunk dictionaries."""
        self._docs: dict[str, KBDocument] = {}
        self._chunks: dict[str, KBChunk] = {}

    def add_document(self, doc: KBDocument, chunks: list[KBChunk]) -> None:
        """Save document and its chunks in memory."""
        self._docs[doc.id] = doc
        for ch in chunks:
            self._chunks[ch.id] = ch

    def get_document(self, doc_id: str) -> KBDocument | None:
        """Return stored KBDocument by id if present."""
        return self._docs.get(doc_id)

    def get_chunk(self, chunk_id: str) -> KBChunk | None:
        """Return stored KBChunk by id if present."""
        return self._chunks.get(chunk_id)

    def list_approved_chunks(self, *, lang: str = "en") -> list[KBChunk]:
        """Return all approved chunks matching lang."""
        return [
            ch
            for ch in self._chunks.values()
            if ch.status == "approved"
            and self._docs.get(ch.document_id, None) is not None
            and self._docs[ch.document_id].status == "approved"
            and ch.lang == lang
        ]


def _cosine(a: list[float], b: list[float]) -> float:
    """Compute dot-product cosine similarity between two unit vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))


class InMemoryVectorStore:
    """In-memory VectorStore using cosine similarity (pgvector comes after DB is up)."""

    def __init__(self) -> None:
        """Initialize empty chunk_id -> embedding map."""
        self._vectors: dict[str, list[float]] = {}

    def upsert(self, chunk_id: str, embedding: list[float]) -> None:
        """Store embedding vector for chunk_id."""
        self._vectors[chunk_id] = embedding

    def search(
        self, query_embedding: list[float], *, candidate_ids: set[str], top_k: int = 10
    ) -> list[tuple[str, float]]:
        """Score candidate_ids by cosine similarity and return top_k descending."""
        scored = [
            (cid, _cosine(query_embedding, emb))
            for cid, emb in self._vectors.items()
            if cid in candidate_ids
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]
