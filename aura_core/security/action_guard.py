"""Two-tier inline safety guard and hardware kill-switch helpers for desktop actions.

Tier 1 (Fast Inline Guard — synchronous, <2ms):
- Blocks password managers, banking/checkout sites, and private/incognito windows.
- Scans extracted screen/UI text for prompt-injection hijack instructions.
- Blocks dangerous hotkeys via explicit allowlist.

Tier 2 (HITL Classification):
- Classifies every desktop action into SAFE_READ | UI_ACTION | SYSTEM_SETTING |
  DELETE_FILE | SEND_MESSAGE | FINANCIAL_SUBMIT | SYSTEM_POWER.
- High-risk categories ALWAYS require explicit user approval before executing.

Hardware Kill Switch:
- Detects manual physical mouse takeover (>15 px delta) and double-tap Escape abort.
"""

from __future__ import annotations

import math
import re
import time
from dataclasses import dataclass
from typing import Any

from aura_core.device.windows.desktop_control import SAFE_HOTKEYS, is_sensitive_window
from aura_core.security.injection import scan_prompt_injection

_HIGH_RISK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("SYSTEM_POWER", re.compile(r"\b(shut\s*down|power\s*off|restart\s+(?:my\s+|the\s+)?(?:laptop|pc|computer)|reboot|sleep\s+(?:my\s+|the\s+)?(?:laptop|pc)|log\s*off|lock\s+screen)\b", re.I)),
    ("DELETE_FILE", re.compile(r"\b(delete|remove|erase|empty\s+recycle\s+bin|format\s+drive|rm\s+-rf|del\s+/)\b", re.I)),
    ("FINANCIAL_SUBMIT", re.compile(r"\b(pay\s+now|place\s+order|complete\s+purchase|transfer\s+money|confirm\s+payment|checkout|buy\s+now)\b", re.I)),
    ("SEND_MESSAGE", re.compile(r"\b(send\s+email|send\s+message|post\s+tweet|publish\s+post|submit\s+form|send\s+reply)\b", re.I)),
    ("SYSTEM_SETTING", re.compile(r"\b(uninstall|disable\s+firewall|turn\s+off\s+defender|registry|bios|uefi|network\s+reset|change\s+password)\b", re.I)),
]


@dataclass(frozen=True)
class ActionGuardDecision:
    allowed: bool
    requires_approval: bool
    risk_category: str
    reason: str
    injection_detected: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "requires_approval": self.requires_approval,
            "risk_category": self.risk_category,
            "reason": self.reason,
            "injection_detected": self.injection_detected,
        }


def classify_action_risk(text: str, *, tool: str = "") -> str:
    """Classify a user request or planned action label into a Tier-2 risk category."""
    if tool in ("system_shutdown", "system_restart", "system_sleep", "system_lock"):
        return "SYSTEM_POWER"
    combined = f"{tool} {text}".strip()
    for category, pat in _HIGH_RISK_PATTERNS:
        if pat.search(combined):
            return category
    if tool in ("desktop_click", "desktop_type", "desktop_hotkey", "desktop_scroll", "open_application"):
        return "UI_ACTION"
    return "SAFE_READ"


def evaluate_inline_guard(
    *,
    window_title: str = "",
    process_name: str = "",
    screen_text: str = "",
    tool: str = "",
    action_label: str = "",
    hotkey_combo: str = "",
) -> ActionGuardDecision:
    """Run Tier-1 fast inline safety checks before any capture upload or desktop action."""
    if is_sensitive_window(window_title, process_name):
        return ActionGuardDecision(
            allowed=False,
            requires_approval=True,
            risk_category="SENSITIVE_WINDOW",
            reason=f"Blocked sensitive window '{window_title or process_name}' (password manager, banking, or private tab).",
        )

    if tool == "desktop_hotkey" and hotkey_combo:
        norm = "+".join(p.strip().lower() for p in hotkey_combo.split("+") if p.strip())
        if norm not in SAFE_HOTKEYS:
            return ActionGuardDecision(
                allowed=False,
                requires_approval=True,
                risk_category="BLOCKED_HOTKEY",
                reason=f"Hotkey '{hotkey_combo}' is blocked because it is outside the safe allowlist.",
            )

    if screen_text:
        inj = scan_prompt_injection(screen_text[:6000])
        if inj.risk_level in ("HIGH", "CRITICAL"):
            return ActionGuardDecision(
                allowed=False,
                requires_approval=True,
                risk_category="PROMPT_INJECTION",
                reason="Hidden prompt-injection pattern detected in screen text — paused for safety.",
                injection_detected=True,
            )

    cat = classify_action_risk(action_label or screen_text, tool=tool)
    if cat in ("SYSTEM_POWER", "DELETE_FILE", "FINANCIAL_SUBMIT", "SEND_MESSAGE", "SYSTEM_SETTING"):
        return ActionGuardDecision(
            allowed=True,
            requires_approval=True,
            risk_category=cat,
            reason=f"Action classified as {cat}; explicit user approval is mandatory.",
        )
    if cat == "UI_ACTION":
        return ActionGuardDecision(
            allowed=True,
            requires_approval=True,
            risk_category=cat,
            reason="Interactive desktop action requires user confirmation.",
        )
    return ActionGuardDecision(
        allowed=True,
        requires_approval=False,
        risk_category="SAFE_READ",
        reason="Read-only inspection permitted.",
    )


class MouseTakeoverGuard:
    """Abort queued actions immediately if the human moves the mouse > threshold_px."""

    def __init__(self, threshold_px: float = 15.0) -> None:
        self.threshold_px = max(5.0, float(threshold_px))
        self._last_agent_pos: tuple[int, int] | None = None
        self._aborted = False
        self._abort_reason = ""
        self._last_esc_ts = 0.0

    def arm(self, agent_x: int, agent_y: int) -> None:
        self._last_agent_pos = (int(agent_x), int(agent_y))
        self._aborted = False
        self._abort_reason = ""

    def reset(self) -> None:
        self._last_agent_pos = None
        self._aborted = False
        self._abort_reason = ""

    def check_mouse_delta(self, cur_x: int, cur_y: int) -> bool:
        """Return True if human took over (movement > threshold_px)."""
        if self._last_agent_pos is None:
            return False
        dx = cur_x - self._last_agent_pos[0]
        dy = cur_y - self._last_agent_pos[1]
        dist = math.hypot(dx, dy)
        if dist > self.threshold_px:
            self._aborted = True
            self._abort_reason = f"Physical mouse moved {dist:.0f} px (human takeover)."
            return True
        return False

    def register_escape_tap(self, now: float | None = None, *, window_s: float = 0.65) -> bool:
        """Return True when Escape is tapped twice inside window_s (double-tap kill switch)."""
        ts = time.monotonic() if now is None else float(now)
        if self._last_esc_ts > 0 and (ts - self._last_esc_ts) <= window_s:
            self._aborted = True
            self._abort_reason = "Double-tap Escape kill switch triggered."
            self._last_esc_ts = 0.0
            return True
        self._last_esc_ts = ts
        return False

    @property
    def aborted(self) -> bool:
        return self._aborted

    @property
    def abort_reason(self) -> str:
        return self._abort_reason
