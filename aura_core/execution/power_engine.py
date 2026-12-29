"""Typed, allowlisted Windows power-management engine (100% deterministic, zero LLM needed).

Supports:
- shutdown (immediate or scheduled delay, e.g. 'in 30 seconds', 'in 2 minutes')
- restart (immediate or scheduled delay)
- sleep
- hibernate
- sign_out
- cancel_shutdown (`shutdown /a`)

Security & honesty guarantees:
- NEVER runs arbitrary LLM-generated shell strings — fixed argv lists only.
- NEVER triggers power-off on ambiguous phrasing, negation, or past-tense mentions.
- Requires explicit action-matched confirmation for shutdown, restart, hibernate, and sign-out.
- Emergency stop cancels any pending scheduled shutdown where Windows permits.
- Distinguishes `command_accepted` / `initiated` from `actual_power_off` (which cannot
  be verified from inside the same shutting-down session).
"""

from __future__ import annotations

import ctypes
import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Any

from aura_core.device.windows.runner import is_windows

CONFIRMATION_REQUIRED_ACTIONS = frozenset({"shutdown", "restart", "hibernate", "sign_out"})

# Sentences mentioning power words in past tense / questions / negations must NEVER trigger power actions
_NON_COMMAND_RE = re.compile(
    r"\b(don'?t|do\s+not|never|not|why\s+did|how\s+to|what\s+is|yesterday|last\s+night|"
    r"randomly|keeps|won'?t|didn'?t|almost|maybe|perhaps|later|if\s+i|should\s+i|could\s+i)\b",
    re.I,
)

_CANCEL_RE = re.compile(
    r"\b(cancel|abort|stop|undo|halt)\b.{0,28}\b(shut\s*down|restart|reboot|power\s*off|timer)\b",
    re.I,
)

_EXPLICIT_DELAY_SEC_RE = re.compile(r"\bin\s+(\d{1,5})\s*(s|sec|secs|second|seconds)\b", re.I)
_EXPLICIT_DELAY_MIN_RE = re.compile(r"\bin\s+(\d{1,4})\s*(m|min|mins|minute|minutes)\b", re.I)


@dataclass(frozen=True)
class PowerIntent:
    action: str  # shutdown | restart | sleep | hibernate | sign_out | cancel_shutdown
    delay_seconds: int
    raw_text: str
    requires_confirmation: bool
    display_title: str
    description: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "delay_seconds": self.delay_seconds,
            "requires_confirmation": self.requires_confirmation,
            "display_title": self.display_title,
            "description": self.description,
        }


def _parse_delay_seconds(text: str, default_s: int) -> int:
    m_sec = _EXPLICIT_DELAY_SEC_RE.search(text)
    if m_sec:
        return max(0, min(int(m_sec.group(1)), 86400))
    m_min = _EXPLICIT_DELAY_MIN_RE.search(text)
    if m_min:
        return max(0, min(int(m_min.group(1)) * 60, 86400))
    return default_s


def parse_power_intent(text: str) -> PowerIntent | None:
    """Deterministically parse genuine Windows power commands (works completely offline)."""
    raw = str(text or "").strip()
    if not raw or len(raw) > 160:
        return None
    low = re.sub(r"^(?:hey\s+aura|aura)[,:\s]+", "", raw.lower()).strip()

    # Always allow cancellation commands first (even if phrasing contains 'stop')
    if _CANCEL_RE.search(low) or low in ("cancel shutdown", "abort shutdown", "stop shutdown"):
        return PowerIntent(
            action="cancel_shutdown",
            delay_seconds=0,
            raw_text=raw,
            requires_confirmation=False,
            display_title="Cancel scheduled shutdown/restart",
            description="Runs `shutdown /a` to abort any pending Windows shutdown or restart timer.",
        )

    # Reject questions, negations, past-tense stories, or hedged speech
    if _NON_COMMAND_RE.search(low) or raw.strip().endswith("?"):
        return None

    # Require direct imperative targeting this laptop/PC/system (or bare command)
    if re.search(r"^\s*(?:please\s+)?(?:shut\s*down|power\s*off|turn\s+off)\s*(?:the\s+|my\s+)?(?:laptop|pc|computer|windows|system|machine)?(?:\s+in\s+\d+\s*(?:s|sec|secs|second|seconds|m|min|mins|minute|minutes))?\s*[.!]*\s*$", low):
        delay = _parse_delay_seconds(low, default_s=15)
        return PowerIntent(
            action="shutdown",
            delay_seconds=delay,
            raw_text=raw,
            requires_confirmation=True,
            display_title=(
                f"Shut down laptop in {delay}s" if delay > 0 else "Shut down laptop immediately"
            ),
            description=f"Schedules Windows shutdown (`shutdown /s /t {delay}`). Unsaved work may be lost.",
        )

    if re.search(r"^\s*(?:please\s+)?(?:restart|reboot)\s*(?:the\s+|my\s+)?(?:laptop|pc|computer|windows|system|machine)?(?:\s+in\s+\d+\s*(?:s|sec|secs|second|seconds|m|min|mins|minute|minutes))?\s*[.!]*\s*$", low):
        delay = _parse_delay_seconds(low, default_s=10)
        return PowerIntent(
            action="restart",
            delay_seconds=delay,
            raw_text=raw,
            requires_confirmation=True,
            display_title=(
                f"Restart laptop in {delay}s" if delay > 0 else "Restart laptop immediately"
            ),
            description=f"Schedules Windows restart (`shutdown /r /t {delay}`). Save open files first.",
        )

    if re.search(r"^\s*(?:please\s+)?hibernate\s*(?:the\s+|my\s+)?(?:laptop|pc|computer|windows|system)?\s*[.!]*\s*$", low):
        return PowerIntent(
            action="hibernate",
            delay_seconds=0,
            raw_text=raw,
            requires_confirmation=True,
            display_title="Hibernate laptop",
            description="Saves session to disk and powers off (`shutdown /h`).",
        )

    if re.search(r"^\s*(?:please\s+)?(?:put\s+(?:the\s+|my\s+)?(?:laptop|pc|computer)\s+to\s+sleep|sleep(?:\s+(?:the\s+|my\s+)?(?:laptop|pc|computer))?)\s*[.!]*\s*$", low):
        return PowerIntent(
            action="sleep",
            delay_seconds=0,
            raw_text=raw,
            requires_confirmation=True,
            display_title="Put laptop to sleep",
            description="Suspends Windows into low-power Sleep mode.",
        )

    if re.search(r"^\s*(?:please\s+)?(?:sign\s*out|log\s*off)(?:\s+(?:of\s+)?(?:windows|my\s+account))?\s*[.!]*\s*$", low):
        return PowerIntent(
            action="sign_out",
            delay_seconds=0,
            raw_text=raw,
            requires_confirmation=True,
            display_title="Sign out of Windows",
            description="Closes open apps and signs out the current Windows user (`shutdown /l`).",
        )

    return None


_ACTION_CONFIRM_PATTERNS: dict[str, re.Pattern[str]] = {
    "shutdown": re.compile(r"\b(?:yes|confirm|proceed|go\s+ahead)\b.{0,24}\b(?:shut\s*(?:it\s+)?down|turn\s+(?:it\s+)?off|power\s+(?:it\s+)?off)\b", re.I),
    "restart": re.compile(r"\b(?:yes|confirm|proceed|go\s+ahead)\b.{0,24}\b(?:restart|reboot)(?:\s+it)?\b", re.I),
    "hibernate": re.compile(r"\b(?:yes|confirm|proceed|go\s+ahead)\b.{0,24}\bhibernate(?:\s+it)?\b", re.I),
    "sleep": re.compile(r"\b(?:yes|confirm|proceed|go\s+ahead)\b.{0,24}\bsleep\b", re.I),
    "sign_out": re.compile(r"\b(?:yes|confirm|proceed|go\s+ahead)\b.{0,24}\b(?:sign\s*out|log\s*off)\b", re.I),
}


def is_explicit_power_confirmation(text: str, pending_action: str) -> bool:
    """Return True ONLY when speech/text explicitly confirms the exact pending power action."""
    low = str(text or "").strip().lower()
    if not low or re.search(r"\b(no|don'?t|do\s+not|cancel|stop|wait|abort|never)\b", low):
        return False
    pat = _ACTION_CONFIRM_PATTERNS.get(pending_action)
    return bool(pat and pat.search(low))


def execute_power_action(action: str, *, delay_seconds: int = 0) -> dict[str, Any]:
    """Execute a strictly allowlisted Windows power action with honest status reporting.

    Returns structured result distinguishing:
    - command_accepted
    - initiation_state (`initiated` | `cancelled` | `no_pending_shutdown` | `failed` | `unsupported_os`)
    - power_off_verifiable (always False for shutdown/restart/hibernate from inside same session)
    """
    act = str(action or "").strip().lower()
    delay = max(0, min(int(delay_seconds), 86400))

    if not is_windows():
        return {
            "ok": False,
            "action": act,
            "command_accepted": False,
            "initiation_state": "unsupported_os",
            "power_off_verifiable": False,
            "error": "Windows power management requires Windows.",
        }

    shutdown_exe = shutil.which("shutdown") or "shutdown"

    if act == "cancel_shutdown":
        proc = subprocess.run(
            [shutdown_exe, "/a"],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        out_txt = (proc.stdout or proc.stderr or "").strip()
        if proc.returncode == 0:
            return {
                "ok": True,
                "action": act,
                "command_accepted": True,
                "initiation_state": "cancelled",
                "power_off_verifiable": False,
                "message": "Scheduled Windows shutdown/restart cancelled.",
            }
        # Windows returns exit code 1116 when no shutdown is scheduled
        no_pending = proc.returncode == 1116 or "no shutdown was in progress" in out_txt.lower()
        return {
            "ok": no_pending,
            "action": act,
            "command_accepted": True,
            "initiation_state": "no_pending_shutdown" if no_pending else "failed",
            "power_off_verifiable": False,
            "message": (
                "No scheduled shutdown was currently active."
                if no_pending
                else (out_txt or f"shutdown /a exited with code {proc.returncode}")
            ),
        }

    if act == "shutdown":
        proc = subprocess.run(
            [shutdown_exe, "/s", "/t", str(delay)],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        ok = proc.returncode == 0
        return {
            "ok": ok,
            "action": act,
            "delay_seconds": delay,
            "command_accepted": ok,
            "initiation_state": "initiated" if ok else "failed",
            "power_off_verifiable": False,
            "message": (
                f"Windows accepted shutdown (timer: {delay}s). Say 'cancel shutdown' or press Stop to abort before power-off. "
                "Actual power-off cannot be verified from inside this running session."
                if ok
                else ((proc.stdout or proc.stderr or "").strip() or f"Exit code {proc.returncode}")
            ),
        }

    if act == "restart":
        proc = subprocess.run(
            [shutdown_exe, "/r", "/t", str(delay)],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        ok = proc.returncode == 0
        return {
            "ok": ok,
            "action": act,
            "delay_seconds": delay,
            "command_accepted": ok,
            "initiation_state": "initiated" if ok else "failed",
            "power_off_verifiable": False,
            "message": (
                f"Windows accepted restart (timer: {delay}s). Say 'cancel shutdown' to abort."
                if ok
                else ((proc.stdout or proc.stderr or "").strip() or f"Exit code {proc.returncode}")
            ),
        }

    if act == "hibernate":
        proc = subprocess.run(
            [shutdown_exe, "/h"],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        ok = proc.returncode == 0
        return {
            "ok": ok,
            "action": act,
            "command_accepted": ok,
            "initiation_state": "initiated" if ok else "failed",
            "power_off_verifiable": False,
            "message": (
                "Windows accepted hibernate command."
                if ok
                else ((proc.stdout or proc.stderr or "").strip() or f"Exit code {proc.returncode} (hibernation may be disabled in Windows power settings).")
            ),
        }

    if act == "sign_out":
        proc = subprocess.run(
            [shutdown_exe, "/l"],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        ok = proc.returncode == 0
        return {
            "ok": ok,
            "action": act,
            "command_accepted": ok,
            "initiation_state": "initiated" if ok else "failed",
            "power_off_verifiable": False,
            "message": "Windows accepted sign-out command." if ok else f"Exit code {proc.returncode}",
        }

    if act == "sleep":
        ok = bool(ctypes.windll.powrprof.SetSuspendState(0, 0, 0))
        return {
            "ok": ok,
            "action": act,
            "command_accepted": ok,
            "initiation_state": "initiated" if ok else "failed",
            "power_off_verifiable": False,
            "message": "Windows accepted sleep request." if ok else "Windows rejected sleep request.",
        }

    return {
        "ok": False,
        "action": act,
        "command_accepted": False,
        "initiation_state": "failed",
        "power_off_verifiable": False,
        "error": f"Power action '{act}' is not in AURA's allowlist.",
    }
