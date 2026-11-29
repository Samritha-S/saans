"""Knowledge base document ingestion and paragraph chunking for approved guides."""

import json
from pathlib import Path
from typing import Any

from app.kb.models import KBChunk, KBDocument
from app.kb.stores import DocumentStore, Embedder, VectorStore

DEFAULT_KB_APPROVED_DIR = Path(__file__).resolve().parents[4] / "kb" / "approved"


def chunk_text(text: str, *, max_chars: int = 900, overlap: int = 150) -> list[str]:
    """Split text on paragraph boundaries into overlapping chunks."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        return []

    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                chunks.append(current)
                if overlap > 0 and len(current) > overlap:
                    raw_tail = current[-overlap:]
                    first_space = raw_tail.find(" ")
                    tail = raw_tail[first_space + 1 :] if first_space != -1 else raw_tail
                else:
                    tail = ""
                current = f"{tail}\n\n{para}".strip() if tail else para
            else:
                chunks.append(para[:max_chars])
                current = para[max(0, max_chars - overlap) :]
    if current:
        chunks.append(current)
    return chunks


def _build_document_and_chunks(
    raw: dict[str, Any], embedder: Embedder, vector_store: VectorStore
) -> tuple[KBDocument, list[KBChunk]]:
    """Build KBDocument and indexed KBChunks from a verified approved JSON payload."""
    doc = KBDocument(
        id=str(raw["id"]),
        source=str(raw["source"]),
        url=str(raw["url"]),
        title=str(raw["title"]),
        lang=str(raw.get("lang", "en")),
        version=str(raw["version"]),
        fetched_at=str(raw["fetched_at"]),
        content_hash=str(raw["content_hash"]),
        status="approved",
    )
    chunks: list[KBChunk] = []
    for idx, part in enumerate(chunk_text(str(raw["text"]))):
        cid = f"{doc.id}_c{idx}"
        ch = KBChunk(
            id=cid,
            document_id=doc.id,
            section=f"section_{idx + 1}",
            text=part,
            lang=doc.lang,
            source=doc.source,
            url=doc.url,
            title=doc.title,
            version=doc.version,
            fetched_at=doc.fetched_at,
            content_hash=doc.content_hash,
            status="approved",
        )
        chunks.append(ch)
        vector_store.upsert(cid, embedder.embed(part))
    return doc, chunks


def load_approved_kb_from_disk(
    doc_store: DocumentStore,
    vector_store: VectorStore,
    embedder: Embedder,
    *,
    approved_dir: Path | None = None,
) -> int:
    """Load ONLY status='approved' documents from kb/approved/*.json.

    Drafts in kb/drafts/ (draft_unreviewed) are never loaded or indexed.
    """
    target_dir = approved_dir or DEFAULT_KB_APPROVED_DIR
    if not target_dir.exists():
        return 0

    loaded = 0
    for path in sorted(target_dir.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw.get("status") != "approved":
            continue
        doc, chunks = _build_document_and_chunks(raw, embedder, vector_store)
        doc_store.add_document(doc, chunks)
        loaded += 1
    return loaded
