"""SQLite persistence for documents, chunks, verification reports, and audit logs."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from aura_core.schemas.evidence import DocumentChunk, DocumentRecord
from aura_core.schemas.permissions import AuditEntry
from aura_core.schemas.reports import ReportSummary, VerificationReport


class AuraStore:
    """Thread-safe lightweight SQLite store (zero external DB dependencies for v0.1)."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    page_count INTEGER NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    uploaded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS document_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    page_number INTEGER,
                    char_start INTEGER NOT NULL,
                    char_end INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    FOREIGN KEY (doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON document_chunks (doc_id);

                CREATE TABLE IF NOT EXISTS reports (
                    report_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    overall_status TEXT NOT NULL,
                    total_claims INTEGER NOT NULL,
                    summary_json TEXT NOT NULL,
                    report_json TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_reports_created_at ON reports (created_at DESC);

                CREATE TABLE IF NOT EXISTS audit_logs (
                    audit_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    permission_level TEXT NOT NULL,
                    action TEXT NOT NULL,
                    purpose TEXT NOT NULL,
                    affected_system TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS diagnostic_sessions (
                    session_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    workflow_type TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    complaint TEXT NOT NULL,
                    status TEXT NOT NULL,
                    hypotheses_count INTEGER NOT NULL,
                    actions_count INTEGER NOT NULL,
                    session_json TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_diag_updated_at ON diagnostic_sessions (updated_at DESC);

                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conversation_messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    meta_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations (conversation_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_msg_conv ON conversation_messages (conversation_id, message_id);

                CREATE TABLE IF NOT EXISTS agent_tasks (
                    task_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    objective TEXT NOT NULL,
                    status TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    task_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS device_profile (
                    profile_id TEXT PRIMARY KEY,
                    profile_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS provider_connections (
                    provider_id TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 0,
                    selected_model TEXT NOT NULL DEFAULT '',
                    role TEXT NOT NULL DEFAULT 'general',
                    base_url TEXT NOT NULL DEFAULT '',
                    last_tested_at TEXT,
                    last_status TEXT NOT NULL DEFAULT 'untested',
                    last_error TEXT,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def ping(self) -> bool:
        try:
            with self._lock, self._connect() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except Exception:
            return False

    # --- Documents ---

    def save_document(self, record: DocumentRecord, chunks: list[DocumentChunk]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO documents
                    (doc_id, filename, content_type, size_bytes, page_count, chunk_count, sha256, uploaded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.doc_id,
                    record.filename,
                    record.content_type,
                    record.size_bytes,
                    record.page_count,
                    len(chunks),
                    record.sha256,
                    record.uploaded_at.isoformat(),
                ),
            )
            conn.executemany(
                """
                INSERT INTO document_chunks
                    (chunk_id, doc_id, filename, chunk_index, page_number, char_start, char_end, text)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        c.chunk_id,
                        c.doc_id,
                        c.filename,
                        c.chunk_index,
                        c.page_number,
                        c.char_start,
                        c.char_end,
                        c.text,
                    )
                    for c in chunks
                ],
            )

    def list_documents(self) -> list[DocumentRecord]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY uploaded_at DESC"
            ).fetchall()
        return [DocumentRecord(**dict(r)) for r in rows]

    def get_document(self, doc_id: str) -> DocumentRecord | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE doc_id = ?", (doc_id,)
            ).fetchone()
        return DocumentRecord(**dict(row)) if row else None

    def delete_document(self, doc_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
            return cur.rowcount > 0

    def get_chunks(self, doc_ids: list[str] | None = None) -> list[DocumentChunk]:
        with self._lock, self._connect() as conn:
            if doc_ids is not None:
                if not doc_ids:
                    return []
                placeholders = ",".join("?" for _ in doc_ids)
                rows = conn.execute(
                    f"SELECT * FROM document_chunks WHERE doc_id IN ({placeholders}) ORDER BY doc_id, chunk_index",
                    doc_ids,
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM document_chunks ORDER BY doc_id, chunk_index"
                ).fetchall()
        return [DocumentChunk(**dict(r)) for r in rows]

    def count_documents(self) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM documents").fetchone()
        return int(row[0]) if row else 0

    # --- Reports ---

    def save_report(self, report: VerificationReport) -> None:
        summary = report.to_summary()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO reports
                    (report_id, created_at, overall_status, total_claims, summary_json, report_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    report.report_id,
                    report.created_at.isoformat(),
                    report.overall_status,
                    len(report.claims),
                    summary.model_dump_json(),
                    report.model_dump_json(),
                ),
            )

    def get_report(self, report_id: str) -> VerificationReport | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT report_json FROM reports WHERE report_id = ?", (report_id,)
            ).fetchone()
        if not row:
            return None
        return VerificationReport.model_validate_json(row["report_json"])

    def list_reports(self, limit: int = 50) -> list[ReportSummary]:
        safe_limit = max(1, min(limit, 200))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT summary_json FROM reports ORDER BY created_at DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return [ReportSummary.model_validate_json(r["summary_json"]) for r in rows]

    def count_reports(self) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM reports").fetchone()
        return int(row[0]) if row else 0

    # --- Audit Logs ---

    def save_audit(self, entry: AuditEntry) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs
                    (audit_id, timestamp, permission_level, action, purpose, affected_system, decision, outcome, details_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.audit_id,
                    entry.timestamp.isoformat(),
                    entry.permission_level.value,
                    entry.action,
                    entry.purpose,
                    entry.affected_system,
                    entry.decision,
                    entry.outcome,
                    json.dumps(entry.details, default=str),
                ),
            )

    def list_audit_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 500))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["details"] = json.loads(item.pop("details_json"))
            result.append(item)
        return result

    # --- Diagnostic Sessions ---

    def save_diagnostic(self, session: Any) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO diagnostic_sessions
                    (session_id, created_at, updated_at, workflow_type, domain, complaint, status, hypotheses_count, actions_count, session_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    updated_at=excluded.updated_at,
                    status=excluded.status,
                    hypotheses_count=excluded.hypotheses_count,
                    actions_count=excluded.actions_count,
                    session_json=excluded.session_json
                """,
                (
                    session.session_id,
                    session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                    session.workflow_type,
                    session.domain,
                    session.complaint,
                    session.status,
                    len(session.hypotheses),
                    len(session.action_plans),
                    session.model_dump_json(),
                ),
            )

    def get_diagnostic(self, session_id: str) -> Any | None:
        from aura_core.diagnostics.schemas import DiagnosticSession

        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT session_json FROM diagnostic_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        return DiagnosticSession.model_validate_json(row["session_json"])

    def list_diagnostics(self, limit: int = 50) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 200))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT session_id, created_at, updated_at, workflow_type, domain, complaint, status, hypotheses_count, actions_count
                FROM diagnostic_sessions
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def count_diagnostics(self) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM diagnostic_sessions").fetchone()
        return int(row[0]) if row else 0

    # --- Conversations (ChatGPT-style persistent history) ---

    def create_conversation(self, title: str = "New chat") -> dict[str, Any]:
        import uuid
        from datetime import datetime, timezone

        cid = f"conv_{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (conversation_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (cid, title, now, now),
            )
        return {"conversation_id": cid, "title": title, "created_at": now, "updated_at": now}

    def list_conversations(self, query: str = "", limit: int = 80) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 200))
        q = query.strip().lower()
        with self._lock, self._connect() as conn:
            if q:
                like = f"%{q}%"
                rows = conn.execute(
                    """
                    SELECT DISTINCT c.conversation_id, c.title, c.created_at, c.updated_at
                    FROM conversations c
                    LEFT JOIN conversation_messages m ON c.conversation_id = m.conversation_id
                    WHERE LOWER(c.title) LIKE ? OR LOWER(m.content) LIKE ?
                    ORDER BY c.updated_at DESC
                    LIMIT ?
                    """,
                    (like, like, safe_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ?",
                    (safe_limit,),
                ).fetchall()
        return [dict(r) for r in rows]

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
        return dict(row) if row else None

    def rename_conversation(self, conversation_id: str, title: str) -> bool:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE conversation_id = ?",
                (title.strip()[:100] or "Untitled chat", now, conversation_id),
            )
            return cur.rowcount > 0

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            )
            return cur.rowcount > 0

    def append_message(
        self,
        *,
        conversation_id: str,
        role: str,
        content: str,
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        meta_obj = meta or {}
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO conversation_messages (conversation_id, role, content, meta_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (conversation_id, role, content, json.dumps(meta_obj, default=str), now),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE conversation_id = ?",
                (now, conversation_id),
            )
            msg_id = int(cur.lastrowid or 0)
        return {
            "message_id": msg_id,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "meta": meta_obj,
            "created_at": now,
        }

    def list_messages(self, conversation_id: str, limit: int = 100) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 500))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT message_id, conversation_id, role, content, meta_json, created_at
                FROM conversation_messages
                WHERE conversation_id = ?
                ORDER BY message_id ASC
                LIMIT ?
                """,
                (conversation_id, safe_limit),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["meta"] = json.loads(d.pop("meta_json"))
            out.append(d)
        return out

    # --- Agent Tasks ---

    def save_agent_task(self, task: dict[str, Any]) -> None:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_tasks (task_id, conversation_id, objective, status, verified, task_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    status=excluded.status,
                    verified=excluded.verified,
                    task_json=excluded.task_json,
                    updated_at=excluded.updated_at
                """,
                (
                    str(task["task_id"]),
                    str(task["conversation_id"]),
                    str(task.get("objective", "")),
                    str(task.get("status", "RUNNING")),
                    1 if task.get("verified") else 0,
                    json.dumps(task, default=str),
                    now,
                ),
            )

    def get_agent_task(self, task_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT task_json FROM agent_tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
        return json.loads(row["task_json"]) if row else None

    # --- Device Profile ---

    def save_device_profile(self, profile: dict[str, Any]) -> None:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO device_profile (profile_id, profile_json, updated_at)
                VALUES ('current', ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    profile_json=excluded.profile_json,
                    updated_at=excluded.updated_at
                """,
                (json.dumps(profile, default=str), now),
            )

    def get_device_profile(self) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT profile_json FROM device_profile WHERE profile_id = 'current'"
            ).fetchone()
        return json.loads(row["profile_json"]) if row else None

    def delete_device_profile(self) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM device_profile WHERE profile_id = 'current'")
            return cur.rowcount > 0

    # --- Provider Connections (NO raw API keys stored in SQLite!) ---

    def save_provider_connection(
        self,
        *,
        provider_id: str,
        enabled: bool,
        selected_model: str,
        role: str = "general",
        base_url: str = "",
        last_tested_at: str | None = None,
        last_status: str = "untested",
        last_error: str | None = None,
    ) -> None:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO provider_connections
                    (provider_id, enabled, selected_model, role, base_url, last_tested_at, last_status, last_error, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider_id) DO UPDATE SET
                    enabled=excluded.enabled,
                    selected_model=excluded.selected_model,
                    role=excluded.role,
                    base_url=excluded.base_url,
                    last_tested_at=COALESCE(excluded.last_tested_at, provider_connections.last_tested_at),
                    last_status=excluded.last_status,
                    last_error=excluded.last_error,
                    updated_at=excluded.updated_at
                """,
                (
                    provider_id,
                    1 if enabled else 0,
                    selected_model,
                    role,
                    base_url,
                    last_tested_at,
                    last_status,
                    last_error,
                    now,
                ),
            )

    def get_provider_connection(self, provider_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM provider_connections WHERE provider_id = ?",
                (provider_id,),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["enabled"] = bool(d["enabled"])
        return d

    def list_provider_connections(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM provider_connections ORDER BY provider_id ASC").fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["enabled"] = bool(d["enabled"])
            out.append(d)
        return out
