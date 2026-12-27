"""AURA Central Interrupt & Freeze Manager (AURA_INTERRUPT_MANAGER).

Coordinates immediate emergency STOP / PAUSE / FREEZE across the Head Agent,
active tasks, model generation, and execution tools.
Rule: Never wait for an LLM to finish before processing a STOP signal.
"""

from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

_STOP_PATTERNS = re.compile(
    r"^\s*(?:hey\s+aura[,\s]+|aura[,\s]+)?(?:stop(?:\s+it|\s+everything|\s+now|\s+that)?|wait|pause|freeze|cancel(?:\s+that|\s+everything)?|halt|don'?t\s+continue|hold\s+on)\s*[.!?]*\s*$",
    re.I,
)


def is_stop_command(text: str) -> bool:
    """Deterministic, zero-latency check for explicit user STOP / FREEZE commands."""
    if not text:
        return False
    return bool(_STOP_PATTERNS.match(text.strip()))


class AutonomyLevel(str, Enum):
    STRICT = "STRICT"    # Level 1: Ask before every consequential change
    GUIDED = "GUIDED"    # Level 2: Read-only automatic, ask before changes
    TRUSTED = "TRUSTED"  # Level 3: Routine pre-authorised low-risk ops, ask before high-risk
    TURBO = "TURBO"      # Level 4: Fast parallel read-only + concise updates (NEVER skips safety/privacy/STOP)


def parse_autonomy_command(text: str) -> AutonomyLevel | None:
    """Detect natural-language autonomy / Turbo mode switches."""
    t = text.lower().strip()
    if re.search(r"\b(disable|turn\s+off|exit|stop)\s+turbo\b|\bnormal\s+mode\b", t):
        return AutonomyLevel.GUIDED
    if re.search(r"\b(turn\s+on|enable|use|switch\s+to)\s+turbo\b|\bas\s+fast\s+as\s+possible\b|\bturbo\s+mode\b", t):
        return AutonomyLevel.TURBO
    if re.search(r"\bask\s+(?:me\s+)?before\s+every\b|\bstrict\s+mode\b|\bextra\s+careful\b", t):
        return AutonomyLevel.STRICT
    if re.search(r"\bguided\s+mode\b|\bharmless\s+checks?\b", t):
        return AutonomyLevel.GUIDED
    if re.search(r"\btrusted\s+mode\b", t):
        return AutonomyLevel.TRUSTED
    return None


class InterruptState(BaseModel):
    frozen: bool = False
    frozen_at_epoch_ms: float | None = None
    reason: str | None = None
    active_task_id: str | None = None
    last_command: str | None = None
    autonomy_level: AutonomyLevel = AutonomyLevel.GUIDED
    cancelled_task_ids: list[str] = Field(default_factory=list)


class AuraInterruptManager:
    """Thread-safe priority interrupt controller."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._frozen = False
        self._frozen_at_ms: float | None = None
        self._reason: str | None = None
        self._active_task_id: str | None = None
        self._last_command: str | None = None
        self._autonomy: AutonomyLevel = AutonomyLevel.GUIDED
        self._cancelled: set[str] = set()
        self._active_event = threading.Event()
        self._active_event.set()  # set == NOT frozen

    def set_autonomy(self, level: AutonomyLevel) -> AutonomyLevel:
        with self._lock:
            self._autonomy = level
            return self._autonomy

    def get_autonomy(self) -> AutonomyLevel:
        with self._lock:
            return self._autonomy

    def is_turbo(self) -> bool:
        with self._lock:
            return self._autonomy == AutonomyLevel.TURBO

    def begin_task(self, task_id: str) -> None:
        with self._lock:
            self._active_task_id = task_id

    def end_task(self, task_id: str) -> None:
        with self._lock:
            if self._active_task_id == task_id:
                self._active_task_id = None

    def is_cancelled(self, task_id: str) -> bool:
        with self._lock:
            return self._frozen or (task_id in self._cancelled)

    def freeze(self, *, reason: str = "User issued STOP command", command: str = "STOP") -> dict[str, Any]:
        """Immediately halt queued/new actions and enter frozen state."""
        now_ms = time.time() * 1000.0
        with self._lock:
            self._frozen = True
            self._frozen_at_ms = now_ms
            self._reason = reason
            self._last_command = command
            self._active_event.clear()
            halted_task = self._active_task_id
            if halted_task:
                self._cancelled.add(halted_task)
            return {
                "frozen": True,
                "frozen_at": datetime.now(timezone.utc).isoformat(),
                "frozen_at_epoch_ms": now_ms,
                "halted_task_id": halted_task,
                "reason": reason,
                "command": command,
                "autonomy_level": self._autonomy.value,
                "message": "Stopped. I've paused everything at its current safe point.",
            }

    def resume(self) -> InterruptState:
        with self._lock:
            self._frozen = False
            self._frozen_at_ms = None
            self._reason = None
            self._active_event.set()
            return self._snapshot_locked()

    def state(self) -> InterruptState:
        with self._lock:
            return self._snapshot_locked()

    def _snapshot_locked(self) -> InterruptState:
        return InterruptState(
            frozen=self._frozen,
            frozen_at_epoch_ms=self._frozen_at_ms,
            reason=self._reason,
            active_task_id=self._active_task_id,
            last_command=self._last_command,
            autonomy_level=self._autonomy,
            cancelled_task_ids=sorted(self._cancelled)[-20:],
        )
