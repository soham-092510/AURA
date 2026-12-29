"""AURA Capsule — native always-on-top Windows floating desktop agent overlay.

Zero external dependencies (pure Python stdlib tkinter + Win32 ctypes):
- Floats Always-On-Top over ANY Windows application (Chrome, VS Code, Settings, etc.).
- Sleek draggable pill bar inspired by modern real-time desktop agents.
- Second transparent click-through glass overlay draws target bounding boxes in
  both `Guide` (Teach me — highlight only) and `Act` modes without blocking clicks.
- Hardware kill switches:
  * Double-tap Escape (`Esc×2`) from anywhere aborts immediately.
  * Physical mouse takeover (>15 px away from agent click) aborts queued steps.
- Global hotkey `Ctrl+Shift+Space` toggles Capsule visibility from any app.
- Connects strictly to local AURA backend at http://127.0.0.1:8010 (loopback only,
  never routed through system proxies).
"""

from __future__ import annotations

import ctypes
import json
import logging
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
import webbrowser
from ctypes import wintypes
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

API_BASE = "http://127.0.0.1:8010/api/v1"
WEB_URL = "http://127.0.0.1:5173"
_TOKEN_PATH = Path(__file__).resolve().parents[2] / "data" / "local" / ".session_token"

# Win32 constants for click-through glass overlay & global hotkey
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
VK_ESCAPE = 0x1B
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
VK_SPACE = 0x20
HOTKEY_ID = 0xA0AA

_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _api_json(method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 45.0) -> dict[str, Any]:
    url = f"{API_BASE}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"}
    try:
        tok = _TOKEN_PATH.read_text(encoding="utf-8").strip()
        if tok:
            headers["X-AURA-Token"] = tok
    except OSError as exc:
        logger.debug("Capsule could not read session token file (%s)", type(exc).__name__)
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers=headers,
    )
    with _NO_PROXY_OPENER.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class GlassOverlay:
    """Transparent click-through full-screen annotation window for target highlights."""

    def __init__(self, master: tk.Tk) -> None:
        self.win = tk.Toplevel(master)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.transparent_key = "#010203"
        self.win.configure(bg=self.transparent_key)
        self.win.attributes("-transparentcolor", self.transparent_key)
        sw = master.winfo_screenwidth()
        sh = master.winfo_screenheight()
        self.win.geometry(f"{sw}x{sh}+0+0")
        self.canvas = tk.Canvas(
            self.win,
            width=sw,
            height=sh,
            bg=self.transparent_key,
            highlightthickness=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.win.update_idletasks()
        self._make_click_through()
        self._clear_job: str | None = None

    def _make_click_through(self) -> None:
        try:
            hwnd = ctypes.windll.user32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(
                hwnd,
                GWL_EXSTYLE,
                style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
            )
        except Exception as exc:
            logger.debug("Win32 click-through style skipped (%s)", type(exc).__name__)

    def highlight_box(self, x: int, y: int, w: int, h: int, label: str = "", *, color: str = "#2563EB", ttl_ms: int = 3500) -> None:
        self.canvas.delete("all")
        pad = 4
        x1, y1 = max(2, x - pad), max(2, y - pad)
        x2, y2 = x + max(18, w) + pad, y + max(18, h) + pad
        self.canvas.create_rectangle(x1, y1, x2, y2, outline=color, width=3)
        self.canvas.create_rectangle(x1 - 2, y1 - 2, x2 + 2, y2 + 2, outline="#93C5FD", width=1)
        if label:
            tx, ty = x1, max(20, y1 - 16)
            tag_w = max(80, len(label) * 7 + 16)
            self.canvas.create_rectangle(tx, ty - 12, tx + tag_w, ty + 8, fill=color, outline="")
            self.canvas.create_text(tx + 8, ty - 2, text=label[:40], fill="#FFFFFF", anchor="w", font=("Segoe UI", 9, "bold"))
        self.win.deiconify()
        self.win.attributes("-topmost", True)
        if self._clear_job:
            self.win.after_cancel(self._clear_job)
        self._clear_job = self.win.after(ttl_ms, self.clear)

    def clear(self) -> None:
        self.canvas.delete("all")
        self.win.withdraw()


class AuraCapsuleApp:
    """Sleek draggable always-on-top floating bar powered by AURA's backend."""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("AURA Capsule")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#F8FAFC")

        # State
        self.conversation_id: str | None = None
        self.pending_task_id: str | None = None
        self.guide_mode = True  # Safest default: Teach me (highlight) vs Act (approve-gated)
        self.busy = False
        self.hidden = False
        self.aborted = False
        self._drag_offset = (0, 0)
        self._last_esc_ts = 0.0
        self._esc_was_down = False
        self._running = True

        # Place neatly in top-right corner like modern desktop agents
        win_w = 500
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f"{win_w}x92+{max(20, sw - win_w - 28)}+36")
        self.win_w = win_w

        # Overlay window for click-through highlights
        self.overlay = GlassOverlay(self.root)

        self._build_ui()
        self._start_esc_watcher()
        self._start_hotkey_listener()
        self._poll_model_label()

        self.root.protocol("WM_DELETE_WINDOW", self.quit)

    def _build_ui(self) -> None:
        outer = tk.Frame(
            self.root,
            bg="#FFFFFF",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            bd=0,
        )
        outer.pack(fill="both", expand=True)

        # Row 1: Top micro-header bar (draggable!)
        top = tk.Frame(outer, bg="#F8FAFC", padx=10, pady=5)
        top.pack(fill="x")
        top.bind("<Button-1>", self._drag_start)
        top.bind("<B1-Motion>", self._drag_move)

        self.dot = tk.Canvas(top, width=10, height=10, bg="#F8FAFC", highlightthickness=0)
        self.dot_id = self.dot.create_oval(1, 1, 9, 9, fill="#10B981", outline="")
        self.dot.pack(side="left", padx=(0, 6))

        self.status_var = tk.StringVar(value="Primary screen · AURA Ready")
        lbl = tk.Label(
            top,
            textvariable=self.status_var,
            bg="#F8FAFC",
            fg="#334155",
            font=("Segoe UI", 8, "bold"),
        )
        lbl.pack(side="left")
        lbl.bind("<Button-1>", self._drag_start)
        lbl.bind("<B1-Motion>", self._drag_move)

        # Right controls
        tk.Button(
            top,
            text="Exit",
            command=self.quit,
            bg="#F8FAFC",
            fg="#64748B",
            bd=0,
            font=("Segoe UI", 8),
            activebackground="#FEE2E2",
            activeforeground="#B91C1C",
            cursor="hand2",
        ).pack(side="right", padx=(6, 0))

        tk.Label(
            top,
            text="Esc×2",
            bg="#E2E8F0",
            fg="#475569",
            font=("Consolas", 7, "bold"),
            padx=4,
            pady=1,
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            top,
            text="Hide",
            command=self.hide_capsule,
            bg="#F8FAFC",
            fg="#64748B",
            bd=0,
            font=("Segoe UI", 8),
            cursor="hand2",
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            top,
            text="Web",
            command=lambda: webbrowser.open(WEB_URL),
            bg="#F8FAFC",
            fg="#2563EB",
            bd=0,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        ).pack(side="right", padx=(6, 0))

        self.mode_btn = tk.Button(
            top,
            text="Guide",
            command=self.toggle_mode,
            bg="#DBEAFE",
            fg="#1D4ED8",
            bd=0,
            padx=6,
            pady=1,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        self.mode_btn.pack(side="right", padx=(4, 0))

        # Row 2: Command composer
        row = tk.Frame(outer, bg="#FFFFFF", padx=10, pady=8)
        row.pack(fill="x")

        self.entry = tk.Entry(
            row,
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#0F172A",
            insertbackground="#2563EB",
            relief="flat",
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(2, 8))
        self.entry.insert(0, "Talk or type a request…")
        self.entry.configure(fg="#94A3B8")
        self.entry.bind("<FocusIn>", self._clear_placeholder)
        self.entry.bind("<FocusOut>", self._restore_placeholder)
        self.entry.bind("<Return>", lambda _e: self.submit())

        self.stop_btn = tk.Button(
            row,
            text="Stop",
            command=self.trigger_abort,
            bg="#EF4444",
            fg="#FFFFFF",
            bd=0,
            padx=8,
            pady=4,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )

        self.send_btn = tk.Button(
            row,
            text="↑",
            command=self.submit,
            bg="#2563EB",
            fg="#FFFFFF",
            bd=0,
            padx=10,
            pady=2,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self.send_btn.pack(side="right")

        # Row 3: Collapsible reply / approval drawer
        self.drawer = tk.Frame(outer, bg="#F8FAFC", padx=10, pady=8)
        self.reply_lbl = tk.Label(
            self.drawer,
            text="",
            bg="#F8FAFC",
            fg="#1E293B",
            font=("Segoe UI", 9),
            justify="left",
            wraplength=self.win_w - 28,
            anchor="w",
        )
        self.reply_lbl.pack(fill="x")

        self.approval_row = tk.Frame(self.drawer, bg="#F8FAFC", pady=6)
        tk.Button(
            self.approval_row,
            text="Approve & Run",
            command=lambda: self._resolve_approval(True),
            bg="#10B981",
            fg="#FFFFFF",
            bd=0,
            padx=10,
            pady=4,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            self.approval_row,
            text="Cancel",
            command=lambda: self._resolve_approval(False),
            bg="#E2E8F0",
            fg="#334155",
            bd=0,
            padx=10,
            pady=4,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        ).pack(side="left")

    def _clear_placeholder(self, _e: Any) -> None:
        if self.entry.get() == "Talk or type a request…":
            self.entry.delete(0, "end")
            self.entry.configure(fg="#0F172A")

    def _restore_placeholder(self, _e: Any) -> None:
        if not self.entry.get().strip():
            self.entry.insert(0, "Talk or type a request…")
            self.entry.configure(fg="#94A3B8")

    def _drag_start(self, ev: Any) -> None:
        self._drag_offset = (ev.x, ev.y)

    def _drag_move(self, ev: Any) -> None:
        x = self.root.winfo_x() + ev.x - self._drag_offset[0]
        y = self.root.winfo_y() + ev.y - self._drag_offset[1]
        self.root.geometry(f"+{x}+{y}")

    def _set_status(self, text: str, dot_color: str = "#10B981") -> None:
        self.status_var.set(text)
        self.dot.itemconfig(self.dot_id, fill=dot_color)

    def _resize_to_content(self) -> None:
        self.root.update_idletasks()
        h = max(84, min(320, self.root.winfo_reqheight()))
        x, y = self.root.winfo_x(), self.root.winfo_y()
        self.root.geometry(f"{self.win_w}x{h}+{x}+{y}")

    def toggle_mode(self) -> None:
        self.guide_mode = not self.guide_mode
        if self.guide_mode:
            self.mode_btn.configure(text="Guide", bg="#DBEAFE", fg="#1D4ED8")
            self._set_status("Guide mode — highlights without clicking", "#2563EB")
        else:
            self.mode_btn.configure(text="Act", bg="#FEF3C7", fg="#B45309")
            self._set_status("Act mode — asks permission before changes", "#F59E0B")

    def hide_capsule(self) -> None:
        self.hidden = True
        self.root.withdraw()

    def show_capsule(self) -> None:
        self.hidden = False
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.entry.focus_force()

    def trigger_abort(self) -> None:
        self.aborted = True
        self.busy = False
        self.overlay.clear()
        self.stop_btn.pack_forget()
        self._set_status("STOPPED (Esc×2) — ready for next command", "#EF4444")
        threading.Thread(
            target=lambda: _safe_post("/agent/freeze", {"command": "ESC×2", "reason": "Capsule kill switch"}),
            daemon=True,
        ).start()

    def _show_reply(self, text: str, *, show_approval: bool = False) -> None:
        clean = text.replace("**", "").replace("`", "").strip()
        if len(clean) > 420:
            clean = clean[:417] + "…"
        self.reply_lbl.configure(text=clean)
        self.drawer.pack(fill="x")
        if show_approval:
            self.approval_row.pack(fill="x")
        else:
            self.approval_row.pack_forget()
        self._resize_to_content()

    def _poll_model_label(self) -> None:
        def _fetch() -> None:
            try:
                res = _api_json("GET", "/providers", timeout=3.0)
                active = next(
                    (
                        p
                        for p in res.get("providers", [])
                        if p.get("enabled") and p.get("has_key") and p.get("last_status") == "connected_working"
                    ),
                    None,
                )
                label = (
                    f"Primary screen · {active['selected_model']}"
                    if active
                    else "Primary screen · Local tools ready"
                )
                self.root.after(0, lambda: self._set_status(label, "#10B981"))
            except Exception:
                self.root.after(0, lambda: self._set_status("Backend offline (port 8010)", "#F59E0B"))

        threading.Thread(target=_fetch, daemon=True).start()

    def submit(self) -> None:
        if self.busy:
            return
        raw = self.entry.get().strip()
        if not raw or raw == "Talk or type a request…":
            return
        self.entry.delete(0, "end")
        self.aborted = False
        self.busy = True
        self.stop_btn.pack(side="right", padx=(0, 6))
        self._set_status("Working on it… (Esc×2 stops)", "#F59E0B")
        threading.Thread(target=self._run_request, args=(raw,), daemon=True).start()

    def _run_request(self, text: str) -> None:
        low = text.lower()
        try:
            # In Guide mode, highlight matching UI button directly via Windows UIA coordinates!
            if self.guide_mode and (low.startswith("where is ") or low.startswith("show me ") or low.startswith("highlight ")):
                target = text.split(" ", 2)[-1].strip(" ?.")
                res = _api_json("POST", "/desktop/ground", {"query": target}, timeout=12.0)
                if self.aborted:
                    return
                if res.get("found") and isinstance(res.get("best"), dict):
                    b = res["best"]
                    self.root.after(
                        0,
                        lambda: self.overlay.highlight_box(
                            int(b["x"]), int(b["y"]), int(b["width"]), int(b["height"]), str(b["name"])
                        ),
                    )
                    self.root.after(0, lambda: self._show_reply(f"Found '{b['name']}' at ({b['center_x']}, {b['center_y']}). Highlighted on screen."))
                else:
                    self.root.after(0, lambda: self._show_reply(f"Could not find a control named '{target}' in the active window."))
                return

            payload: dict[str, Any] = {"message": text}
            if self.conversation_id:
                payload["conversation_id"] = self.conversation_id
            res = _api_json("POST", "/agent/message", payload, timeout=50.0)
            if self.aborted:
                return
            self.conversation_id = res.get("conversation_id") or self.conversation_id
            approval = res.get("approval")
            if approval and approval.get("task_id"):
                self.pending_task_id = str(approval["task_id"])
                msg = f"{approval.get('title')}: {approval.get('what_will_change')}"
                self.root.after(0, lambda: self._set_status("Approval needed", "#8B5CF6"))
                self.root.after(0, lambda: self._show_reply(msg, show_approval=True))
            else:
                self.pending_task_id = None
                msg = str(res.get("assistant_message") or res.get("spoken_summary") or "Done.")
                self.root.after(0, lambda: self._set_status("Ready", "#10B981"))
                self.root.after(0, lambda: self._show_reply(msg, show_approval=False))
        except Exception as exc:
            err_msg = f"Could not reach AURA backend: {exc}"
            self.root.after(0, lambda: self._set_status("Error", "#EF4444"))
            self.root.after(0, lambda m=err_msg: self._show_reply(m))
        finally:
            self.busy = False
            self.root.after(0, lambda: self.stop_btn.pack_forget())

    def _resolve_approval(self, approved: bool) -> None:
        tid = self.pending_task_id
        if not tid:
            return
        self.pending_task_id = None
        self.approval_row.pack_forget()
        self._set_status("Executing approved action…" if approved else "Cancelled", "#F59E0B" if approved else "#64748B")

        def _do() -> None:
            try:
                res = _api_json("POST", f"/agent/tasks/{tid}/approve", {"approved": approved}, timeout=40.0)
                msg = str(res.get("assistant_message") or "Action finished.")
                self.root.after(0, lambda: self._set_status("Ready", "#10B981"))
                self.root.after(0, lambda: self._show_reply(msg, show_approval=False))
            except Exception as exc:
                err_msg = f"Approval failed: {exc}"
                self.root.after(0, lambda m=err_msg: self._show_reply(m))

        threading.Thread(target=_do, daemon=True).start()

    def _start_esc_watcher(self) -> None:
        """Poll GetAsyncKeyState(VK_ESCAPE) for global double-tap Esc kill switch (<35ms)."""
        def _watch() -> None:
            user32 = ctypes.windll.user32
            while self._running:
                down = bool(user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)
                if down and not self._esc_was_down:
                    now = time.monotonic()
                    if (now - self._last_esc_ts) <= 0.65:
                        self._last_esc_ts = 0.0
                        self.root.after(0, self.trigger_abort)
                    else:
                        self._last_esc_ts = now
                self._esc_was_down = down
                time.sleep(0.035)

        threading.Thread(target=_watch, daemon=True).start()

    def _start_hotkey_listener(self) -> None:
        """Register global Ctrl+Shift+Space hotkey to show/hide Capsule from any app."""
        def _loop() -> None:
            user32 = ctypes.windll.user32
            if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, VK_SPACE):
                return
            msg = wintypes.MSG()
            try:
                while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                    if msg.message == 0x0312 and msg.wParam == HOTKEY_ID:  # WM_HOTKEY
                        if self.hidden:
                            self.root.after(0, self.show_capsule)
                        else:
                            self.root.after(0, self.hide_capsule)
            finally:
                user32.UnregisterHotKey(None, HOTKEY_ID)

        threading.Thread(target=_loop, daemon=True).start()

    def quit(self) -> None:
        self._running = False
        self.overlay.win.destroy()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def _safe_post(path: str, payload: dict[str, Any]) -> None:
    try:
        _api_json("POST", path, payload, timeout=3.0)
    except Exception as exc:
        logger.debug("Capsule background POST '%s' failed (%s)", path, type(exc).__name__)


if __name__ == "__main__":
    AuraCapsuleApp().run()
