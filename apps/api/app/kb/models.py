"""Pydantic models for knowledge base documents, chunks, and retrieved passages."""

from typing import Literal

from pydantic import BaseModel

DocStatus = Literal["approved", "draft_unreviewed", "retired"]


class KBDocument(BaseModel):
    """Approved or draft knowledge base document with provenance metadata."""

    id: str
    source: str
    url: str
    title: str
    lang: str = "en"
    version: str
    fetched_at: str
    content_hash: str
    status: DocStatus


class KBChunk(BaseModel):
    """Chunked passage linked to a KBDocument."""

    id: str
    document_id: str
    section: str
    text: str
    lang: str = "en"
    source: str
    url: str
    title: str
    version: str
    fetched_at: str
    content_hash: str
    status: DocStatus


class RetrievedPassage(BaseModel):
    """Retrieved passage with hybrid relevance score."""

    chunk: KBChunk
    score: float
