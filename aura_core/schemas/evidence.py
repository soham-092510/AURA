"""Evidence provenance and ingested document schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SourceType(str, Enum):
    UPLOADED_DOCUMENT = "UPLOADED_DOCUMENT"
    USER_CONTEXT = "USER_CONTEXT"
    CONVERSATION_HISTORY = "CONVERSATION_HISTORY"
    DETERMINISTIC_MATH = "DETERMINISTIC_MATH"
    DETERMINISTIC_CODE = "DETERMINISTIC_CODE"


class EvidenceItem(BaseModel):
    evidence_id: str
    source_id: str
    source_type: SourceType
    source_name: str
    passage: str
    location: str = Field(
        default="unknown", description="Page number, chunk index, or turn index"
    )
    relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    reliability_note: str = Field(
        default="User-provided or deterministic local check; verify primary sources when critical."
    )
    retrieved_at: datetime = Field(default_factory=utc_now)


class DocumentRecord(BaseModel):
    doc_id: str
    filename: str
    content_type: str
    size_bytes: int
    page_count: int = 1
    chunk_count: int = 0
    sha256: str
    uploaded_at: datetime = Field(default_factory=utc_now)


class DocumentChunk(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    chunk_index: int
    page_number: int | None = None
    char_start: int
    char_end: int
    text: str
