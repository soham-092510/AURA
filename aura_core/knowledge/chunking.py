"""Deterministic paragraph/window text chunking preserving page and character provenance."""

from __future__ import annotations

import uuid

from aura_core.schemas.evidence import DocumentChunk


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    doc_id: str,
    filename: str,
    chunk_size: int = 900,
    overlap: int = 150,
) -> list[DocumentChunk]:
    """Split (page_number, text) pairs into overlapping chunks with exact provenance."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap >= chunk_size:
        overlap = max(0, chunk_size // 4)

    chunks: list[DocumentChunk] = []
    chunk_index = 0
    step = chunk_size - overlap

    for page_number, raw_text in pages:
        text = raw_text.strip()
        if not text:
            continue
        if len(text) <= chunk_size:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"chk_{uuid.uuid4().hex[:12]}",
                    doc_id=doc_id,
                    filename=filename,
                    chunk_index=chunk_index,
                    page_number=page_number,
                    char_start=0,
                    char_end=len(text),
                    text=text,
                )
            )
            chunk_index += 1
            continue

        start = 0
        while start < len(text):
            end = min(len(text), start + chunk_size)
            # Snap end to a clean sentence/word boundary when possible
            if end < len(text):
                boundary = max(text.rfind(". ", start + chunk_size // 2, end), text.rfind("\n", start + chunk_size // 2, end))
                if boundary > start:
                    end = boundary + 1
            snippet = text[start:end].strip()
            if snippet:
                chunks.append(
                    DocumentChunk(
                        chunk_id=f"chk_{uuid.uuid4().hex[:12]}",
                        doc_id=doc_id,
                        filename=filename,
                        chunk_index=chunk_index,
                        page_number=page_number,
                        char_start=start,
                        char_end=end,
                        text=snippet,
                    )
                )
                chunk_index += 1
            if end >= len(text):
                break
            start = max(start + 1, min(end - overlap, start + step))

    return chunks
