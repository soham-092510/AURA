"""Secure document upload, listing, and deletion endpoints."""

from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from aura_core.knowledge.ingestion import DocumentIngestionError, ingest_document
from aura_core.schemas.evidence import DocumentRecord
from aura_core.schemas.permissions import AuditEntry, PermissionLevel
from services.api.dependencies import AppContainer

logger = logging.getLogger(__name__)

router = APIRouter(tags=["documents"])


@router.post("/documents/upload", response_model=DocumentRecord)
async def upload_document(
    request: Request,
    file: Annotated[UploadFile, File(...)],
) -> DocumentRecord:
    c: AppContainer = request.app.state.container
    max_bytes = c.settings.max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size ({c.settings.max_upload_mb} MB).",
        )

    try:
        record, chunks = ingest_document(
            filename=file.filename or "document.txt",
            content=content,
            content_type=file.content_type or "application/octet-stream",
            upload_dir=c.settings.upload_dir,
            max_bytes=max_bytes,
        )
    except DocumentIngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    c.store.save_document(record, chunks)
    c.store.save_audit(
        AuditEntry(
            audit_id=f"aud_{uuid.uuid4().hex[:12]}",
            permission_level=PermissionLevel.P1_READ_SUPPLIED,
            action="documents.upload",
            purpose="Ingest user-supplied document for local evidence retrieval",
            affected_system="aura_knowledge_store",
            decision="ALLOWED",
            outcome="SUCCESS",
            details={
                "doc_id": record.doc_id,
                "filename": record.filename,
                "chunks": record.chunk_count,
                "size_bytes": record.size_bytes,
            },
        )
    )
    return record


@router.get("/documents", response_model=list[DocumentRecord])
async def list_documents(request: Request) -> list[DocumentRecord]:
    c: AppContainer = request.app.state.container
    return c.store.list_documents()


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, request: Request) -> dict[str, object]:
    c: AppContainer = request.app.state.container
    doc = c.store.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")

    deleted = c.store.delete_document(doc_id)
    # Remove stored file matching generated doc_id safely
    for path in c.settings.upload_dir.glob(f"{doc_id}.*"):
        try:
            path.unlink()
        except OSError as exc:
            logger.debug("Could not unlink deleted document file (%s)", type(exc).__name__)

    c.store.save_audit(
        AuditEntry(
            audit_id=f"aud_{uuid.uuid4().hex[:12]}",
            permission_level=PermissionLevel.P4_MODIFY_FILES_SETTINGS,
            action="documents.delete",
            purpose="User deleted uploaded document",
            affected_system="aura_knowledge_store",
            decision="ALLOWED",
            outcome="SUCCESS" if deleted else "ERROR",
            details={"doc_id": doc_id, "filename": doc.filename},
        )
    )
    return {"deleted": deleted, "doc_id": doc_id}
