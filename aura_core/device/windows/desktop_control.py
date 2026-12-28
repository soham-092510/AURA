"""Native Windows full-screen capture, privacy guard, and safe ctypes input control.

Zero extra third-party installs required (uses built-in Windows .NET System.Drawing
for primary-monitor capture and Win32 user32.dll via ctypes for fast input).

Inspired by safety patterns in Valen-Team/open-skydive & Microsoft Hybrid-Computer-Use:
- Sensitive-window blackout/guard blocks accidental cloud upload of password managers,
  banking pages, or private/incognito browser windows.
- Strictly bounded normalized coordinates (0..1000) mapped cleanly to actual monitor pixels.
- Allowlisted safe hotkeys only (blocks destructive shortcuts like Alt+F4 or Win+R).
- All JPEG captures live in memory — no stale screenshots left on disk.
"""

from __future__ import annotations

import base64
import ctypes
import hashlib
import platform
import re
import struct
import zlib
from ctypes import wintypes
from typing import Any

# Window titles/processes that must NOT be silently captured and sent to a cloud vision LLM
SENSITIVE_WINDOW_RE = re.compile(
    r"\b(1password|bitwarden|keepass|lastpass|dashlane|nordpass|credential\s+manager|"
    r"bank|banking|paypal|razorpay|paytm|netbanking|credit\s+card|checkout|private\s+browsing|"
    r"inprivate|incognito|authenticator|wallet|seed\s+phrase)\b",
    re.I,
)

# Strictly allowlisted safe hotkeys (normalized lowercase keys joined with '+')
SAFE_HOTKEYS: dict[str, tuple[int, ...]] = {
    "enter": (0x0D,),
    "esc": (0x1B,),
    "escape": (0x1B,),
    "tab": (0x09,),
    "space": (0x20,),
    "backspace": (0x08,),
    "up": (0x26,),
    "down": (0x28,),
    "left": (0x25,),
    "right": (0x27,),
    "f5": (0x74,),
    "ctrl+a": (0x11, 0x41),
    "ctrl+c": (0x11, 0x43),
    "ctrl+f": (0x11, 0x46),
    "ctrl+l": (0x11, 0x4C),
    "ctrl+s": (0x11, 0x53),
    "ctrl+t": (0x11, 0x54),
    "ctrl+v": (0x11, 0x56),
    "ctrl+w": (0x11, 0x57),
    "ctrl+z": (0x11, 0x5A),
    "alt+tab": (0x12, 0x09),
    "win+s": (0x5B, 0x53),
    "win+d": (0x5B, 0x44),
}


def is_sensitive_window(title: str, process_name: str = "") -> bool:
    """Return True if the active window looks like a password manager, bank, or private tab."""
    combined = f"{title} {process_name}".strip()
    return bool(combined and SENSITIVE_WINDOW_RE.search(combined))


def get_primary_screen_size() -> tuple[int, int]:
    """Return (width, height) of the primary monitor in pixels."""
    if platform.system().lower() != "windows":
        return 1920, 1080
    user32 = ctypes.windll.user32
    return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))


def _encode_png_rgb(width: int, height: int, rgb_rows: list[bytes]) -> bytes:
    """Minimal pure-stdlib PNG encoder (zero external deps, zero PowerShell)."""
    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + row for row in rgb_rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, level=4)) + _chunk(b"IEND", b"")


def _capture_primary_screen_png_bytes(*, max_width: int = 1280) -> tuple[int, int, int, int, bytes]:
    """Capture the primary monitor via 64-bit-safe Win32 GDI BitBlt/StretchBlt + GetDIBits."""
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32

    # Explicit 64-bit HANDLE signatures so ctypes never truncates HDC/HBITMAP pointers!
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.DeleteDC.restype = wintypes.BOOL
    gdi32.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
    gdi32.SetStretchBltMode.restype = ctypes.c_int
    gdi32.BitBlt.argtypes = [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
    ]
    gdi32.BitBlt.restype = wintypes.BOOL
    gdi32.StretchBlt.argtypes = [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
    ]
    gdi32.StretchBlt.restype = wintypes.BOOL
    gdi32.GetDIBits.argtypes = [
        wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
        ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT,
    ]
    gdi32.GetDIBits.restype = ctypes.c_int

    orig_w = int(user32.GetSystemMetrics(0))
    orig_h = int(user32.GetSystemMetrics(1))
    if orig_w <= 0 or orig_h <= 0:
        raise RuntimeError("Primary monitor returned invalid dimensions.")

    target_w = min(orig_w, max(640, min(int(max_width), 1920)))
    target_h = max(1, int(round(orig_h * target_w / orig_w)))

    hdc_screen = user32.GetDC(None)
    if not hdc_screen:
        raise RuntimeError("GetDC(0) failed (desktop may be locked or non-interactive).")
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_screen, target_w, target_h)
    old_obj = gdi32.SelectObject(hdc_mem, hbmp)
    try:
        if target_w == orig_w and target_h == orig_h:
            ok = gdi32.BitBlt(hdc_mem, 0, 0, target_w, target_h, hdc_screen, 0, 0, 0x00CC0020)  # SRCCOPY
        else:
            gdi32.SetStretchBltMode(hdc_mem, 4)  # HALFTONE
            ok = gdi32.StretchBlt(
                hdc_mem, 0, 0, target_w, target_h, hdc_screen, 0, 0, orig_w, orig_h, 0x00CC0020
            )
        if not ok:
            err_code = int(ctypes.windll.kernel32.GetLastError())
            raise RuntimeError(
                f"Windows denied screen capture (Win32 error {err_code}). "
                "This happens when the screen is locked, on a UAC secure desktop, or inside a restricted background shell. "
                "Unlock your desktop and launch AURA from your normal terminal to capture the full screen."
            )

        class _BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        bmi = _BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.biWidth = target_w
        bmi.biHeight = -target_h  # top-down rows
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0  # BI_RGB

        buf_size = target_w * target_h * 4
        buf = ctypes.create_string_buffer(buf_size)
        got = gdi32.GetDIBits(hdc_mem, hbmp, 0, target_h, buf, ctypes.byref(bmi), 0)
        if got == 0:
            raise RuntimeError("GetDIBits failed to read captured pixels.")

        bgra = buf.raw
        stride = target_w * 4
        # Convert BGRA -> tightly packed RGB rows (fast slice assignment!)
        rgb_rows: list[bytes] = []
        for y in range(target_h):
            row = bgra[y * stride : (y + 1) * stride]
            rgb = bytearray(target_w * 3)
            rgb[0::3] = row[2::4]
            rgb[1::3] = row[1::4]
            rgb[2::3] = row[0::4]
            rgb_rows.append(bytes(rgb))
        return orig_w, orig_h, target_w, target_h, _encode_png_rgb(target_w, target_h, rgb_rows)
    finally:
        gdi32.SelectObject(hdc_mem, old_obj)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(None, hdc_screen)


def capture_full_screen_jpeg_b64(
    *,
    max_width: int = 1280,
    quality: int = 68,
) -> dict[str, Any]:
    """Capture the entire primary monitor in memory as base64 PNG via Win32 GDI (no PowerShell).

    Returns dict with keys: ok, width, height, orig_width, orig_height,
    mime_type, size_bytes, sha256_short, image_b64 (never written to disk).
    """
    del quality  # PNG is lossless; kept for caller compatibility
    if platform.system().lower() != "windows":
        return {"ok": False, "supported": False, "error": "Screen capture currently requires Windows."}

    try:
        orig_w, orig_h, target_w, target_h, png_bytes = _capture_primary_screen_png_bytes(max_width=max_width)
    except Exception as exc:
        return {"ok": False, "supported": True, "error": f"{type(exc).__name__}: {exc}"}

    b64 = base64.b64encode(png_bytes).decode("ascii")
    digest = hashlib.sha256(png_bytes).hexdigest()[:12]
    return {
        "ok": True,
        "supported": True,
        "orig_width": orig_w,
        "orig_height": orig_h,
        "width": target_w,
        "height": target_h,
        "mime_type": "image/png",
        "size_bytes": len(png_bytes),
        "sha256_short": digest,
        "image_b64": b64,
    }


def norm_to_pixel(nx: float, ny: float, width: int, height: int) -> tuple[int, int]:
    """Convert normalized 0..1000 coordinates into clamped pixel (x, y)."""
    cx = max(0.0, min(1000.0, float(nx)))
    cy = max(0.0, min(1000.0, float(ny)))
    px = max(0, min(width - 1, int(round(cx / 1000.0 * width))))
    py = max(0, min(height - 1, int(round(cy / 1000.0 * height))))
    return px, py


# --- Win32 SendInput structs for safe Unicode typing & shortcuts ---
_INPUT_KEYBOARD = 1
_KEYEVENTF_UNICODE = 0x0004
_KEYEVENTF_KEYUP = 0x0002
_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004
_MOUSEEVENTF_RIGHTDOWN = 0x0008
_MOUSEEVENTF_RIGHTUP = 0x0010
_MOUSEEVENTF_WHEEL = 0x0800


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("mi", _MOUSEINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]


def _send_unicode_text(text: str) -> int:
    user32 = ctypes.windll.user32
    sent = 0
    for ch in text[:500]:
        code = ord(ch)
        down = _INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(0, code, _KEYEVENTF_UNICODE, 0, 0)))
        up = _INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(0, code, _KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP, 0, 0)))
        arr = (_INPUT * 2)(down, up)
        sent += int(user32.SendInput(2, arr, ctypes.sizeof(_INPUT)))
    return sent


def _send_vk_combo(vks: tuple[int, ...]) -> None:
    user32 = ctypes.windll.user32
    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, _KEYEVENTF_KEYUP, 0)


def perform_desktop_click(
    nx: float,
    ny: float,
    *,
    button: str = "left",
    double: bool = False,
) -> dict[str, Any]:
    """Move cursor to normalized (0..1000) coordinate and click safely."""
    if platform.system().lower() != "windows":
        return {"ok": False, "error": "Desktop click is currently Windows-only."}
    w, h = get_primary_screen_size()
    px, py = norm_to_pixel(nx, ny, w, h)
    user32 = ctypes.windll.user32
    user32.SetCursorPos(px, py)
    down, up = (
        (_MOUSEEVENTF_RIGHTDOWN, _MOUSEEVENTF_RIGHTUP)
        if button == "right"
        else (_MOUSEEVENTF_LEFTDOWN, _MOUSEEVENTF_LEFTUP)
    )
    repeats = 2 if double and button != "right" else 1
    for _ in range(repeats):
        user32.mouse_event(down, 0, 0, 0, 0)
        user32.mouse_event(up, 0, 0, 0, 0)
    return {
        "ok": True,
        "action": "double_click" if double else f"{button}_click",
        "pixel_x": px,
        "pixel_y": py,
        "norm_x": round(max(0.0, min(1000.0, float(nx))), 1),
        "norm_y": round(max(0.0, min(1000.0, float(ny))), 1),
        "screen": f"{w}x{h}",
    }


def perform_desktop_type(text: str, *, press_enter: bool = False) -> dict[str, Any]:
    """Type Unicode text into the currently focused control (capped at 500 chars)."""
    if platform.system().lower() != "windows":
        return {"ok": False, "error": "Desktop typing is currently Windows-only."}
    clean = str(text or "")[:500]
    if not clean:
        return {"ok": False, "error": "No text supplied to type."}
    _send_unicode_text(clean)
    if press_enter:
        _send_vk_combo((0x0D,))
    return {"ok": True, "action": "type_text", "chars": len(clean), "pressed_enter": press_enter}


def perform_desktop_hotkey(combo: str) -> dict[str, Any]:
    """Press an allowlisted safe keyboard shortcut (blocks dangerous combos)."""
    if platform.system().lower() != "windows":
        return {"ok": False, "error": "Desktop hotkeys are currently Windows-only."}
    norm = "+".join(p.strip().lower() for p in str(combo or "").split("+") if p.strip())
    vks = SAFE_HOTKEYS.get(norm)
    if vks is None:
        return {
            "ok": False,
            "error": f"Hotkey '{combo}' is not in AURA's safe allowlist ({', '.join(sorted(SAFE_HOTKEYS))}).",
        }
    _send_vk_combo(vks)
    return {"ok": True, "action": "hotkey", "hotkey": norm}


def perform_desktop_scroll(direction: str = "down", clicks: int = 4) -> dict[str, Any]:
    """Scroll vertically at the current pointer position."""
    if platform.system().lower() != "windows":
        return {"ok": False, "error": "Desktop scrolling is currently Windows-only."}
    amt = max(1, min(int(clicks), 12)) * 120
    delta = -amt if direction.strip().lower() != "up" else amt
    ctypes.windll.user32.mouse_event(_MOUSEEVENTF_WHEEL, 0, 0, delta, 0)
    return {"ok": True, "action": "scroll", "direction": "up" if delta > 0 else "down", "clicks": amt // 120}
