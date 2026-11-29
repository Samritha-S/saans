import hashlib
import math
import re
from typing import Protocol

from app.kb.models import KBChunk, KBDocument

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    """Embedding model interface."""

    def embed(self, text: str) -> list[float]: ...


class FakeEmbedder:
    """Deterministic hashed-token embedder for unit and retrieval tests."""

    def __init__(self, dims: int = 128) -> None:
        self.dims = dims

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dims
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec
        features = list(tokens) + [
            f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)
        ]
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

    def add_document(self, doc: KBDocument, chunks: list[KBChunk]) -> None: ...
    def get_document(self, doc_id: str) -> KBDocument | None: ...
    def list_approved_chunks(self, *, lang: str = "en") -> list[KBChunk]: ...


class VectorStore(Protocol):
    """Interface for vector similarity search over KB chunks."""

    def upsert(self, chunk_id: str, embedding: list[float]) -> None: ...
    def search(
        self, query_embedding: list[float], *, candidate_ids: set[str], top_k: int = 10
    ) -> list[tuple[str, float]]: ...


class InMemoryDocumentStore:
    """In-memory DocumentStore (Postgres implementation comes after DB is up)."""

    def __init__(self) -> None:
        self._docs: dict[str, KBDocument] = {}
        self._chunks: dict[str, KBChunk] = {}

    def add_document(self, doc: KBDocument, chunks: list[KBChunk]) -> None:
        self._docs[doc.id] = doc
        for ch in chunks:
            self._chunks[ch.id] = ch

    def get_document(self, doc_id: str) -> KBDocument | None:
        return self._docs.get(doc_id)

    def get_chunk(self, chunk_id: str) -> KBChunk | None:
        return self._chunks.get(chunk_id)

    def list_approved_chunks(self, *, lang: str = "en") -> list[KBChunk]:
        return [
            ch
            for ch in self._chunks.values()
            if ch.status == "approved"
            and self._docs.get(ch.document_id, None) is not None
            and self._docs[ch.document_id].status == "approved"
            and ch.lang == lang
        ]


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b, strict=True))


class InMemoryVectorStore:
    """In-memory VectorStore using cosine similarity (pgvector comes after DB is up)."""

    def __init__(self) -> None:
        self._vectors: dict[str, list[float]] = {}

    def upsert(self, chunk_id: str, embedding: list[float]) -> None:
        self._vectors[chunk_id] = embedding

    def search(
        self, query_embedding: list[float], *, candidate_ids: set[str], top_k: int = 10
    ) -> list[tuple[str, float]]:
        scored = [
            (cid, _cosine(query_embedding, emb))
            for cid, emb in self._vectors.items()
            if cid in candidate_ids
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]
