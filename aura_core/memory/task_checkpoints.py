"""Durable Persistent Task Memory & Crash/Reboot Resume Engine (SQLite transactional WAL).

Survives app crashes, unexpected shutdowns, battery depletion, and planned Windows restarts:
- Full 18-state task lifecycle machine.
- Transactional SQLite checkpoints with idempotency keys (`completed_actions`) so
  already-succeeded steps are NEVER blindly repeated after a reboot.
- Fresh-approval rule: after restart/recovery, any pending approval is explicitly
  marked `needs_fresh_approval=True` — old approvals are never treated as unlimited.
- Optional, strictly user-opted-in Windows Startup Resume registration (HKCU Run key,
  no admin privileges required, OFF by default).
"""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aura_core.device.windows.runner import is_windows

logger = logging.getLogger(__name__)

TASK_STATES: tuple[str, ...] = (
    "CREATED",
    "UNDERSTANDING",
    "INVESTIGATING",
    "DIAGNOSING",
    "PLANNING",
    "WAITING_FOR_APPROVAL",
    "EXECUTING",
    "VERIFYING",
    "WAITING_FOR_RESTART",
    "RESTART_REQUESTED",
    "SYSTEM_OFFLINE",
    "WAITING_FOR_LOGIN",
    "RESUMING",
    "RECOVERING",
    "PARTIALLY_RESOLVED",
    "RESOLVED",
    "BLOCKED",
    "CANCELLED",
)

RESUMABLE_STATES = frozenset(
    {
        "CREATED",
        "UNDERSTANDING",
        "INVESTIGATING",
        "DIAGNOSING",
        "PLANNING",
        "WAITING_FOR_APPROVAL",
        "EXECUTING",
        "VERIFYING",
        "WAITING_FOR_RESTART",
        "RESTART_REQUESTED",
        "SYSTEM_OFFLINE",
        "WAITING_FOR_LOGIN",
        "RESUMING",
        "RECOVERING",
        "PARTIALLY_RESOLVED",
    }
)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PersistentTaskStore:
    """Crash-safe SQLite store for multi-step task checkpoints, idempotency, and prompt history."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=FULL;")
        return conn

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS persistent_tasks (
                    task_id TEXT PRIMARY KEY,
                    original_request TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    state TEXT NOT NULL DEFAULT 'CREATED',
                    evidence_json TEXT NOT NULL DEFAULT '{}',
                    hypotheses_json TEXT NOT NULL DEFAULT '[]',
                    completed_actions_json TEXT NOT NULL DEFAULT '[]',
                    pending_approval_json TEXT,
                    failed_actions_json TEXT NOT NULL DEFAULT '[]',
                    active_app_context TEXT NOT NULL DEFAULT '',
                    next_planned_action TEXT NOT NULL DEFAULT '',
                    verification_criteria TEXT NOT NULL DEFAULT '',
                    resume_instructions TEXT NOT NULL DEFAULT '',
                    restart_reason TEXT NOT NULL DEFAULT '',
                    checkpoint_count INTEGER NOT NULL DEFAULT 1,
                    needs_fresh_approval INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS task_checkpoint_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    state TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    snapshot_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS prompt_history (
                    prompt_id TEXT PRIMARY KEY,
                    idea TEXT NOT NULL,
                    generated_prompt TEXT NOT NULL,
                    repo_context_json TEXT NOT NULL DEFAULT '{}',
                    provider_used TEXT NOT NULL DEFAULT 'deterministic',
                    created_at TEXT NOT NULL
                );
                """
            )

    def save_checkpoint(
        self,
        *,
        task_id: str | None = None,
        original_request: str,
        description: str = "",
        state: str = "INVESTIGATING",
        evidence: dict[str, Any] | None = None,
        hypotheses: list[str] | None = None,
        completed_action: dict[str, Any] | None = None,
        failed_action: dict[str, Any] | None = None,
        pending_approval: dict[str, Any] | None = None,
        active_app_context: str = "",
        next_planned_action: str = "",
        verification_criteria: str = "",
        resume_instructions: str = "",
        restart_reason: str = "",
        note: str = "",
    ) -> dict[str, Any]:
        """Transactionally create or advance a durable task checkpoint."""
        clean_state = state.strip().upper()
        if clean_state not in TASK_STATES:
            raise ValueError(f"Unsupported task state '{state}'. Allowed: {', '.join(TASK_STATES)}")

        tid = task_id or f"pt_{uuid.uuid4().hex[:10]}"
        now = _utc_iso()

        with self._conn() as conn:
            row = conn.execute("SELECT * FROM persistent_tasks WHERE task_id = ?", (tid,)).fetchone()
            if row is None:
                ev = evidence or {}
                hyps = list(hypotheses or [])
                done_list = [completed_action] if completed_action else []
                fail_list = [failed_action] if failed_action else []
                count = 1
                conn.execute(
                    """
                    INSERT INTO persistent_tasks (
                        task_id, original_request, description, state, evidence_json,
                        hypotheses_json, completed_actions_json, pending_approval_json,
                        failed_actions_json, active_app_context, next_planned_action,
                        verification_criteria, resume_instructions, restart_reason,
                        checkpoint_count, needs_fresh_approval, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        tid,
                        original_request,
                        description or original_request[:140],
                        clean_state,
                        json.dumps(ev),
                        json.dumps(hyps),
                        json.dumps(done_list),
                        json.dumps(pending_approval) if pending_approval is not None else None,
                        json.dumps(fail_list),
                        active_app_context,
                        next_planned_action,
                        verification_criteria,
                        resume_instructions,
                        restart_reason,
                        count,
                        now,
                        now,
                    ),
                )
            else:
                ev = json.loads(row["evidence_json"] or "{}")
                if evidence:
                    ev.update(evidence)
                hyps = list(hypotheses) if hypotheses is not None else json.loads(row["hypotheses_json"] or "[]")
                done_list = json.loads(row["completed_actions_json"] or "[]")
                # Enforce idempotency key deduplication so steps never duplicate on replay!
                if completed_action:
                    ikey = str(completed_action.get("idempotency_key") or completed_action.get("action") or "")
                    existing_keys = {str(a.get("idempotency_key") or a.get("action") or "") for a in done_list}
                    if not ikey or ikey not in existing_keys:
                        done_list.append({**completed_action, "timestamp": now})
                fail_list = json.loads(row["failed_actions_json"] or "[]")
                if failed_action:
                    fail_list.append({**failed_action, "timestamp": now})
                count = int(row["checkpoint_count"]) + 1
                new_pending = (
                    json.dumps(pending_approval)
                    if pending_approval is not None
                    else row["pending_approval_json"]
                )
                conn.execute(
                    """
                    UPDATE persistent_tasks SET
                        description = ?, state = ?, evidence_json = ?, hypotheses_json = ?,
                        completed_actions_json = ?, pending_approval_json = ?, failed_actions_json = ?,
                        active_app_context = ?, next_planned_action = ?, verification_criteria = ?,
                        resume_instructions = ?, restart_reason = ?, checkpoint_count = ?, updated_at = ?
                    WHERE task_id = ?
                    """,
                    (
                        description or row["description"],
                        clean_state,
                        json.dumps(ev),
                        json.dumps(hyps),
                        json.dumps(done_list),
                        new_pending,
                        json.dumps(fail_list),
                        active_app_context or row["active_app_context"],
                        next_planned_action or row["next_planned_action"],
                        verification_criteria or row["verification_criteria"],
                        resume_instructions or row["resume_instructions"],
                        restart_reason or row["restart_reason"],
                        count,
                        now,
                        tid,
                    ),
                )

            conn.execute(
                "INSERT INTO task_checkpoint_log (task_id, state, note, snapshot_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (tid, clean_state, note or f"Checkpoint #{count}", json.dumps({"next": next_planned_action}), now),
            )
            saved = conn.execute("SELECT * FROM persistent_tasks WHERE task_id = ?", (tid,)).fetchone()
        return self._row_to_dict(saved)

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "task_id": row["task_id"],
            "original_request": row["original_request"],
            "description": row["description"],
            "state": row["state"],
            "evidence": json.loads(row["evidence_json"] or "{}"),
            "hypotheses": json.loads(row["hypotheses_json"] or "[]"),
            "completed_actions": json.loads(row["completed_actions_json"] or "[]"),
            "pending_approval": json.loads(row["pending_approval_json"]) if row["pending_approval_json"] else None,
            "failed_actions": json.loads(row["failed_actions_json"] or "[]"),
            "active_app_context": row["active_app_context"],
            "next_planned_action": row["next_planned_action"],
            "verification_criteria": row["verification_criteria"],
            "resume_instructions": row["resume_instructions"],
            "restart_reason": row["restart_reason"],
            "checkpoint_count": int(row["checkpoint_count"]),
            "needs_fresh_approval": bool(row["needs_fresh_approval"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM persistent_tasks WHERE task_id = ?", (task_id,)).fetchone()
        return self._row_to_dict(row) if row else None

    def list_tasks(self, *, resumable_only: bool = False, limit: int = 40) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM persistent_tasks ORDER BY updated_at DESC LIMIT ?",
                (max(1, min(int(limit), 100)),),
            ).fetchall()
        items = [self._row_to_dict(r) for r in rows]
        if resumable_only:
            items = [i for i in items if i["state"] in RESUMABLE_STATES]
        return items

    def get_task_timeline(self, task_id: str) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT state, note, snapshot_json, created_at FROM task_checkpoint_log WHERE task_id = ? ORDER BY id ASC",
                (task_id,),
            ).fetchall()
        return [
            {
                "state": r["state"],
                "note": r["note"],
                "snapshot": json.loads(r["snapshot_json"] or "{}"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def resume_after_restart(self, task_id: str, *, fresh_evidence: dict[str, Any] | None = None) -> dict[str, Any]:
        """Restore a task after reboot/crash, enforcing fresh approvals and idempotency."""
        task = self.get_task(task_id)
        if task is None:
            raise KeyError(f"Persistent task '{task_id}' not found.")

        completed_keys = [
            str(a.get("idempotency_key") or a.get("action") or "")
            for a in task["completed_actions"]
            if a.get("idempotency_key") or a.get("action")
        ]
        had_pending_approval = task["pending_approval"] is not None
        now = _utc_iso()

        merged_ev = dict(task["evidence"])
        if fresh_evidence:
            merged_ev["post_restart_evidence"] = fresh_evidence
            merged_ev["post_restart_checked_at"] = now

        with self._conn() as conn:
            conn.execute(
                """
                UPDATE persistent_tasks
                SET state = 'RESUMING', evidence_json = ?, needs_fresh_approval = ?,
                    checkpoint_count = checkpoint_count + 1, updated_at = ?
                WHERE task_id = ?
                """,
                (json.dumps(merged_ev), 1 if had_pending_approval else 0, now, task_id),
            )
            conn.execute(
                "INSERT INTO task_checkpoint_log (task_id, state, note, snapshot_json, created_at) VALUES (?, 'RESUMING', ?, ?, ?)",
                (
                    task_id,
                    "Task resumed after restart/recovery — fresh approval required for pending actions."
                    if had_pending_approval
                    else "Task resumed after restart/recovery from last durable checkpoint.",
                    json.dumps({"skipped_idempotency_keys": completed_keys}),
                    now,
                ),
            )
        restored = self.get_task(task_id)
        return {
            "ok": True,
            "task": restored,
            "skipped_completed_keys": completed_keys,
            "requires_fresh_approval": had_pending_approval,
            "message": (
                f"Restored task '{task_id}' ({len(completed_keys)} completed step(s) skipped to avoid duplicates). "
                + ("Pending actions require fresh user confirmation after restart." if had_pending_approval else "Ready to continue with fresh device evidence.")
            ),
        }

    def save_prompt_entry(
        self,
        *,
        idea: str,
        generated_prompt: str,
        repo_context: dict[str, Any],
        provider_used: str = "deterministic",
    ) -> dict[str, Any]:
        pid = f"pr_{uuid.uuid4().hex[:10]}"
        now = _utc_iso()
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO prompt_history (prompt_id, idea, generated_prompt, repo_context_json, provider_used, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (pid, idea, generated_prompt, json.dumps(repo_context), provider_used, now),
            )
        return {
            "prompt_id": pid,
            "idea": idea,
            "generated_prompt": generated_prompt,
            "repo_context": repo_context,
            "provider_used": provider_used,
            "created_at": now,
        }

    def list_prompt_history(self, *, limit: int = 20) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM prompt_history ORDER BY created_at DESC LIMIT ?",
                (max(1, min(int(limit), 60)),),
            ).fetchall()
        return [
            {
                "prompt_id": r["prompt_id"],
                "idea": r["idea"],
                "generated_prompt": r["generated_prompt"],
                "repo_context": json.loads(r["repo_context_json"] or "{}"),
                "provider_used": r["provider_used"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]


# --- Opt-in HKCU Windows Startup Resume helper (zero admin, OFF by default) ---
_RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE_NAME = "AURA_Resume_Agent"


def get_startup_resume_status() -> dict[str, Any]:
    if not is_windows():
        return {"supported": False, "enabled": False, "command": ""}
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, _RUN_VALUE_NAME)
            return {"supported": True, "enabled": True, "command": str(val)}
    except FileNotFoundError:
        return {"supported": True, "enabled": False, "command": ""}
    except Exception as exc:
        return {"supported": True, "enabled": False, "command": "", "error": str(exc)}


def set_startup_resume_enabled(enabled: bool, *, script_path: Path | None = None) -> dict[str, Any]:
    """Explicitly enable/disable opt-in HKCU user-session startup resume (never silent)."""
    if not is_windows():
        return {"ok": False, "supported": False, "enabled": False, "error": "Windows only."}
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                target = str((script_path or (Path(__file__).resolve().parents[2] / "scripts" / "launch_aura_capsule.ps1")).resolve())
                cmd = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{target}"'
                winreg.SetValueEx(key, _RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                return {"ok": True, "supported": True, "enabled": True, "command": cmd}
            try:
                winreg.DeleteValue(key, _RUN_VALUE_NAME)
            except FileNotFoundError:
                logger.debug("Startup resume registry entry already absent")
            return {"ok": True, "supported": True, "enabled": False, "command": ""}
    except Exception as exc:
        return {"ok": False, "supported": True, "enabled": False, "error": str(exc)}
