"""Secure document ingestion for TXT, Markdown, and PDF files."""

from __future__ import annotations

import hashlib
import io
import re
import uuid
from pathlib import Path

from pypdf import PdfReader

from aura_core.knowledge.chunking import chunk_pages
from aura_core.schemas.evidence import DocumentChunk, DocumentRecord

ALLOWED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf"}


class DocumentIngestionError(ValueError):
    """Raised when an uploaded document fails validation or text extraction."""


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal and unsafe characters for display metadata."""
    base = Path(filename or "document.txt").name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base).strip()
    return cleaned or "document.txt"


def extract_pages_from_bytes(filename: str, content: bytes) -> tuple[list[tuple[int, str]], int]:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentIngestionError(
            f"Unsupported file type '{ext or 'none'}'. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )
    if not content:
        raise DocumentIngestionError("Uploaded file is empty.")

    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            pages: list[tuple[int, str]] = []
            for idx, page in enumerate(reader.pages, start=1):
                extracted = page.extract_text() or ""
                if extracted.strip():
                    pages.append((idx, extracted))
            if not pages:
                raise DocumentIngestionError(
                    "PDF contains no extractable text (it may be scanned/image-only; OCR is not enabled in v0.1)."
                )
            return pages, len(reader.pages)
        except DocumentIngestionError:
            raise
        except Exception as exc:
            raise DocumentIngestionError("Failed to parse PDF document.") from exc

    # TXT / Markdown
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        text = content.decode("latin-1", errors="replace")
    if not text.strip():
        raise DocumentIngestionError("Uploaded text document contains no readable text.")
    return [(1, text)], 1


def ingest_document(
    *,
    filename: str,
    content: bytes,
    content_type: str,
    upload_dir: Path,
    max_bytes: int,
) -> tuple[DocumentRecord, list[DocumentChunk]]:
    """Validate, persist safely with generated ID, and chunk a document."""
    if len(content) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise DocumentIngestionError(
            f"File exceeds maximum allowed size ({limit_mb:.1f} MB)."
        )

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    pages, page_count = extract_pages_from_bytes(safe_name, content)

    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    sha256 = hashlib.sha256(content).hexdigest()

    # Store safely using generated ID — never user-supplied path
    upload_dir.mkdir(parents=True, exist_ok=True)
    storage_path = (upload_dir / f"{doc_id}{ext}").resolve()
    if storage_path.parent != upload_dir.resolve():
        raise DocumentIngestionError("Invalid storage path.")
    storage_path.write_bytes(content)

    chunks = chunk_pages(pages, doc_id=doc_id, filename=safe_name)
    record = DocumentRecord(
        doc_id=doc_id,
        filename=safe_name,
        content_type=content_type or "application/octet-stream",
        size_bytes=len(content),
        page_count=page_count,
        chunk_count=len(chunks),
        sha256=sha256,
    )
    return record, chunks
