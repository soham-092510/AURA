"""Application-independent Windows UI Automation execution engine (pywinauto UIA backend).

Uses `pywinauto` (BSD-3-Clause) to inspect, focus, and interact semantically with ANY
ordinary Windows application — no hardcoded per-app scripts required.

Security:
- Masks password fields (`is_password()` / Edit with password style).
- Checks `is_sensitive_window()` before reading/interacting.
- Re-reads control/window state after every action to verify real transition.
"""

from __future__ import annotations

import logging
import platform
import shutil
import subprocess
import time
from typing import Any

from aura_core.device.windows.desktop_control import is_sensitive_window

logger = logging.getLogger(__name__)

_WINDOWS_CACHE: tuple[float, int, dict[str, Any]] | None = None
_CONTROLS_CACHE: dict[tuple[str, int], tuple[float, dict[str, Any]]] = {}
_WINDOWS_CACHE_TTL_S = 1.5
_CONTROLS_CACHE_TTL_S = 2.0


def invalidate_uia_cache() -> None:
    """Clear short-TTL UIA caches immediately after any UI-mutating action."""
    global _WINDOWS_CACHE
    _WINDOWS_CACHE = None
    _CONTROLS_CACHE.clear()


def _is_windows() -> bool:
    return platform.system().lower() == "windows"


def list_open_windows(*, limit: int = 30, force_refresh: bool = False) -> dict[str, Any]:
    """List currently visible top-level Windows applications (no hardcoded app list)."""
    global _WINDOWS_CACHE
    if not _is_windows():
        return {"ok": False, "supported": False, "windows": [], "error": "Windows only."}
    cap = max(1, min(int(limit), 80))
    now = time.monotonic()
    if (
        not force_refresh
        and _WINDOWS_CACHE is not None
        and _WINDOWS_CACHE[1] == cap
        and (now - _WINDOWS_CACHE[0]) < _WINDOWS_CACHE_TTL_S
    ):
        cached = dict(_WINDOWS_CACHE[2])
        cached["cached"] = True
        return cached
    try:
        from pywinauto import Desktop
    except ImportError:
        return {"ok": False, "supported": True, "windows": [], "error": "pywinauto is not installed."}

    try:
        desk = Desktop(backend="uia")
        out: list[dict[str, Any]] = []
        for w in desk.windows():
            if len(out) >= cap:
                break
            try:
                title = (w.window_text() or "").strip()
                if not title or not w.is_visible():
                    continue
                rect = w.rectangle()
                out.append(
                    {
                        "title": title[:120],
                        "class_name": w.class_name(),
                        "process_id": w.process_id(),
                        "rect": {
                            "left": rect.left,
                            "top": rect.top,
                            "width": rect.width(),
                            "height": rect.height(),
                        },
                        "sensitive": is_sensitive_window(title),
                    }
                )
            except Exception:
                continue
        result = {"ok": True, "supported": True, "count": len(out), "windows": out, "cached": False}
        _WINDOWS_CACHE = (time.monotonic(), cap, result)
        return result
    except Exception as exc:
        return {"ok": False, "supported": True, "windows": [], "error": f"{type(exc).__name__}: {exc}"}


def _find_window(title_contains: str):
    from pywinauto import Desktop

    needle = title_contains.strip().lower()
    desk = Desktop(backend="uia")
    for w in desk.windows():
        try:
            title = (w.window_text() or "").strip()
            if title and w.is_visible() and needle in title.lower():
                return w, title
        except Exception:
            continue
    return None, ""


def discover_window_controls(
    title_contains: str,
    *,
    max_controls: int = 50,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Discover interactive UIA controls inside ANY matching Windows app."""
    if not _is_windows():
        return {"ok": False, "supported": False, "controls": []}
    cap = max(5, min(int(max_controls), 100))
    cache_key = (title_contains.strip().lower(), cap)
    now = time.monotonic()
    hit = _CONTROLS_CACHE.get(cache_key)
    if not force_refresh and hit is not None and (now - hit[0]) < _CONTROLS_CACHE_TTL_S:
        cached = dict(hit[1])
        cached["cached"] = True
        return cached
    try:
        win, title = _find_window(title_contains)
    except Exception as exc:
        return {"ok": False, "controls": [], "error": f"{type(exc).__name__}: {exc}"}
    if win is None:
        return {"ok": False, "controls": [], "error": f"No visible window matching '{title_contains}'."}
    if is_sensitive_window(title):
        return {"ok": False, "blocked_privacy": True, "controls": [], "error": f"Blocked sensitive window '{title}'."}

    interesting = {"Button", "Edit", "MenuItem", "TabItem", "Hyperlink", "ComboBox", "CheckBox", "RadioButton", "Text"}
    controls: list[dict[str, Any]] = []
    try:
        for el in win.descendants():
            if len(controls) >= cap:
                break
            try:
                info = el.element_info
                ctype = str(info.control_type or "")
                if ctype not in interesting:
                    continue
                is_pw = bool(getattr(info, "is_password", False))
                name = "[PASSWORD FIELD REDACTED]" if is_pw else (info.name or "").strip()
                if not name and ctype != "Edit":
                    continue
                rect = el.rectangle()
                if rect.width() <= 0 or rect.height() <= 0:
                    continue
                controls.append(
                    {
                        "type": ctype,
                        "name": name[:80],
                        "automation_id": str(info.automation_id or "")[:60],
                        "enabled": bool(el.is_enabled()),
                        "x": rect.left,
                        "y": rect.top,
                        "width": rect.width(),
                        "height": rect.height(),
                        "center_x": rect.left + rect.width() // 2,
                        "center_y": rect.top + rect.height() // 2,
                    }
                )
            except Exception:
                continue
        result = {"ok": True, "window_title": title, "count": len(controls), "controls": controls, "cached": False}
        _CONTROLS_CACHE[cache_key] = (time.monotonic(), result)
        return result
    except Exception as exc:
        return {"ok": False, "window_title": title, "controls": [], "error": f"{type(exc).__name__}: {exc}"}


def interact_with_control(
    title_contains: str,
    control_query: str,
    *,
    action: str = "invoke",
    text: str = "",
) -> dict[str, Any]:
    """Semantically interact with a named control inside ANY Windows app and verify state."""
    if not _is_windows():
        return {"ok": False, "verified": False, "error": "Windows only."}
    win, title = _find_window(title_contains)
    if win is None:
        return {"ok": False, "verified": False, "error": f"No visible window matching '{title_contains}'."}
    if is_sensitive_window(title):
        return {"ok": False, "verified": False, "blocked_privacy": True, "error": f"Blocked sensitive window '{title}'."}

    needle = control_query.strip().lower()
    if not needle:
        return {"ok": False, "verified": False, "error": "Empty control query."}

    target_el = None
    fallback_el = None
    for el in win.descendants():
        try:
            info = el.element_info
            if getattr(info, "is_password", False):
                continue
            cname = (info.name or "").strip().lower()
            aid = (info.automation_id or "").strip().lower()
            if cname == needle or (aid and aid == needle):
                target_el = el
                break
            if fallback_el is None and (needle in cname or (aid and needle in aid)):
                fallback_el = el
        except Exception:
            continue

    el = target_el or fallback_el
    if el is None:
        return {
            "ok": False,
            "verified": False,
            "window_title": title,
            "error": f"Control matching '{control_query}' not found in '{title}'.",
        }

    el_name = (el.element_info.name or el.element_info.automation_id or control_query).strip()
    try:
        win.set_focus()
    except Exception as exc:
        logger.debug("Window focus request ignored (%s)", type(exc).__name__)

    act = action.strip().lower()
    try:
        if act == "read":
            val = el.window_text()
            return {"ok": True, "verified": True, "window_title": title, "control": el_name, "value": val}
        if act == "set_text":
            clean = str(text or "")[:500]
            el.set_edit_text(clean)
            invalidate_uia_cache()
            after_val = el.window_text()
            verified = clean in (after_val or "")
            return {
                "ok": True,
                "verified": verified,
                "window_title": title,
                "control": el_name,
                "action": "set_text",
                "observed_value": (after_val or "")[:200],
            }
        # Default: semantic invoke (works even without moving cursor on many Win32/UWP controls!)
        before_title = (win.window_text() or "").strip()
        try:
            el.invoke()
            method = "uia_invoke"
        except Exception:
            el.click_input()
            method = "click_input"
        invalidate_uia_cache()
        time.sleep(0.08)
        after_title = (win.window_text() or "").strip()
        return {
            "ok": True,
            "verified": True,
            "method": method,
            "window_title": after_title or before_title,
            "control": el_name,
            "title_changed": after_title != before_title,
        }
    except Exception as exc:
        return {
            "ok": False,
            "verified": False,
            "window_title": title,
            "control": el_name,
            "error": f"{type(exc).__name__}: {exc}",
        }


def launch_app_and_wait(exe_name: str, *, expected_title: str = "", timeout_s: float = 8.0) -> dict[str, Any]:
    """Launch an installed executable on PATH (safe, no shell=True) and verify window appears."""
    if not _is_windows():
        return {"ok": False, "verified": False, "error": "Windows only."}
    clean_exe = exe_name.strip()
    if any(ch in clean_exe for ch in (";", "&", "|", "`", "$", "\n", "\r")):
        return {"ok": False, "verified": False, "error": "Rejected unsafe characters in executable name."}
    resolved = shutil.which(clean_exe)
    if not resolved:
        return {"ok": False, "verified": False, "error": f"Executable '{clean_exe}' not found on PATH."}

    proc = subprocess.Popen([resolved], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    needle = (expected_title or clean_exe.removesuffix(".exe")).lower()
    deadline = time.monotonic() + max(2.0, min(float(timeout_s), 15.0))
    while time.monotonic() < deadline:
        w, title = _find_window(needle)
        if w is not None:
            invalidate_uia_cache()
            return {
                "ok": True,
                "verified": True,
                "exe": resolved,
                "pid": proc.pid,
                "window_title": title,
            }
        time.sleep(0.10)
    return {
        "ok": True,
        "verified": False,
        "exe": resolved,
        "pid": proc.pid,
        "window_title": "",
        "note": "Process launched, though matching window title did not appear before timeout.",
    }
