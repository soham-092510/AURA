# AURA Architecture — Real-Time Hybrid Desktop & AI Reliability Platform

AURA combines a **local-first FastAPI intelligence backend** (`services/api/`), a **provider-independent React ONE-CHAT web interface** (`apps/web/`), and a **native always-on-top Windows floating desktop overlay (`AURA Capsule`, `apps/desktop/aura_capsule.py`)** inspired by modern real-time desktop agents.

## Core Design Principles

1. **Hybrid UI Grounding (Accessibility Tree First, Vision Fallback)**
   - Primary: Windows UI Automation (`aura_core/device/windows/uia.py`) extracts interactive controls (`id`, `type`, `name`, `enabled`, `x`, `y`, `width`, `height`, `center_x`, `center_y`) with password fields redacted.
   - Secondary: In-memory Win32 GDI screen capture (`aura_core/device/windows/desktop_control.py`) + **Google Gemini Multimodal Vision** (`inlineData` PNG) for custom canvases, web apps, and visual errors.
2. **Volatile RAM Only**
   - Screen captures stay in volatile memory as base64 bytes for the active request and are never persisted to disk.
3. **Dual-Path Reliability**
   - Deterministic OS diagnostics (camera PnP/FrameServer, Wi-Fi, ISP, Bluetooth, SMART disks, RAM/GPU, UIA tree, safe files) work even when zero LLM API keys are configured.
   - The LLM orchestrator (`aura_core/agent/orchestrator.py`) rotates across healthy models (`gemini-3.5-flash-lite` <-> `gemini-3.1-flash-lite`) on transient `503`/`429`/`timeout`, skips rotation on `401`, and falls back to local Ollama when reachable.
4. **Native Always-On-Top Floating Overlay (`AURA Capsule`)**
   - Built with Python stdlib `tkinter` + Win32 `ctypes` (`WS_EX_TOPMOST`, `WS_EX_LAYERED`, `WS_EX_TRANSPARENT`) — zero extra installs and tiny RAM footprint.
   - Includes a **click-through glass annotation overlay** that draws glowing target boxes in **Guide (`Teach me`)** and **Act** modes without stealing mouse clicks.
   - Global hotkey (`Ctrl+Shift+Space`), double-tap `Escape` kill switch, and `>15px` physical mouse-takeover abort.
5. **Speculative Action Queue with Diff Validation**
   - Actions execute sequentially only while the kill switch is clear and active window/state guards hold. Destructive or power actions (`SYSTEM_POWER`, `DELETE_FILE`, `SEND_MESSAGE`, `FINANCIAL_SUBMIT`) pause for explicit human approval.

## Directory Layout

| Path | Responsibility |
| --- | --- |
| `aura_core/agent/` | Head Agent, ReAct orchestrator, ACI tool registry, full-screen vision agent, safe file helpers |
| `aura_core/device/windows/` | Read-only diagnostics, UIA bounding-box inspector, native Win32 GDI capture & `SendInput` controls |
| `aura_core/models/` | DPAPI-backed multi-provider plugin manager, Gemini/OpenAI/Anthropic/Ollama adapters, model fallback |
| `aura_core/security/` | Two-tier inline `action_guard.py`, prompt-injection scanner, Windows DPAPI credential vault |
| `services/api/` | FastAPI server bound strictly to `127.0.0.1:8010` |
| `apps/web/` | Full ONE-CHAT React/TypeScript web UI + Theme Studio + Compact browser HUD |
| `apps/desktop/` | Native always-on-top Windows `AURA Capsule` + click-through glass annotation overlay |
| `scripts/` | One-click launcher (`launch_aura_capsule.ps1`) |
