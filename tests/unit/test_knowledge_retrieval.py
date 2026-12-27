"""Unit tests for chunking, ingestion, and lexical BM25 retrieval."""

from __future__ import annotations

from pathlib import Path

from aura_core.knowledge.chunking import chunk_pages
from aura_core.knowledge.ingestion import ingest_document, sanitize_filename
from aura_core.knowledge.retrieval import retrieve_from_chunks, retrieve_from_inline_context


def test_sanitize_filename_blocks_traversal() -> None:
    assert sanitize_filename("../../etc/passwd.txt") == "passwd.txt"
    assert sanitize_filename("my report (final).md") == "my report _final_.md"


def test_chunk_pages_preserves_provenance() -> None:
    pages = [(1, "Alpha sentence. " * 80), (2, "Beta final page content.")]
    chunks = chunk_pages(pages, doc_id="doc_test", filename="sample.pdf", chunk_size=250, overlap=50)
    assert len(chunks) >= 2
    assert chunks[0].page_number == 1
    assert chunks[-1].page_number == 2
    assert all(c.doc_id == "doc_test" for c in chunks)


def test_ingest_and_retrieve_txt(tmp_path: Path) -> None:
    body = (
        b"AURA is a local-first AI reliability platform.\n\n"
        b"The initial release AURA v0.1 focuses on claim extraction, evidence provenance, and deterministic math checks."
    )
    record, chunks = ingest_document(
        filename="notes.txt",
        content=body,
        content_type="text/plain",
        upload_dir=tmp_path,
        max_bytes=1024 * 1024,
    )
    assert record.chunk_count == len(chunks)
    assert (tmp_path / f"{record.doc_id}.txt").exists()

    hits = retrieve_from_chunks("What does AURA v0.1 focus on?", chunks)
    assert len(hits) >= 1
    assert "deterministic math" in hits[0].passage.lower()
    assert hits[0].source_name == "notes.txt"


def test_inline_context_retrieval() -> None:
    hits = retrieve_from_inline_context(
        "Python was released in 1991",
        "Python is a language first released in 1991 by Guido van Rossum.\n\nRust focuses on memory safety.",
    )
    assert len(hits) >= 1
    assert "1991" in hits[0].passage
