# AURA Current State Audit (Verified from Codebase)

**Audit date:** 2026-12-29 · **Commit baseline:** `fdf9332` · **Test baseline:** `84 passed, 1 warning` (`pytest`), `ruff` clean.

| Subsystem | Files | Actual Status | Honest Evidence |
| --- | --- | --- | --- |
| **One-Chat Web UI & Themes** | `apps/web/src/App.tsx`, `ThemeStudioView.tsx`, `CommandsGuideModal.tsx` | **Implemented & verified** | Runs on `http://127.0.0.1:5173`. Persistent SQLite chat history, 240 theme combos, `Esc` kill-switch, Compact HUD, top-right Guide popover. |
| **AI Provider Plugins & DPAPI Vault** | `aura_core/models/plugin_manager.py`, `providers/*.py`, `security/credentials.py` | **Implemented & verified** | Windows DPAPI encryption, 1-click Save & Verify, model rotation (`gemini-3.5-flash-lite` <-> `gemini-3.1-flash-lite`), clean JSON error parsing, Ollama fallback. Note: stored OpenAI key returns `401`. |
| **Deterministic Diagnostics** | `aura_core/device/windows/{camera,wifi,bluetooth,network,system_health}.py` | **Implemented & verified** | Read-only Windows checks independent of any LLM. Camera PnP confirmed absent even in HP UEFI F2. |
| **AI Reliability & MCP Server** | `aura_core/reliability/*.py`, `services/mcp/server.py` | **Implemented & verified** | Claim extraction, deterministic math/AST checks, PDF/TXT/MD ingestion, prompt-injection scanner, MCP stdio server. |
| **Head Agent & ReAct Orchestrator** | `aura_core/agent/{head_agent,orchestrator,tool_registry}.py` | **Partially implemented** | Bounded 5-step JSON ReAct loop with 14 allowlisted read-only tools. **Gap:** no general-purpose native-app control (`pywinauto`), no real browser DOM executor (`Playwright`), no live research + report executor, no Excel execution. |
| **Safe File Operations** | `aura_core/agent/safe_files.py` | **Partially implemented** | `list`, `search`, `create_folder`, `create_text_file` verified. **Gap:** missing `read_file`, `rename_file`, `move_file`, `organize_folder` with rollback/verification. |
| **Native Windows Desktop Control** | `aura_core/device/windows/{desktop_control,uia}.py`, `security/action_guard.py` | **Partially implemented / unverified live capture** | UIA `BoundingRectangle` works; Win32 `BitBlt` returned `error 6` in non-interactive background shell (unverified in normal terminal). **Gap:** relies on raw clicks/coords rather than `pywinauto` semantic `invoke()` / `set_edit_text()` / window discovery across arbitrary apps. |
| **Desktop Capsule Overlay** | `apps/desktop/aura_capsule.py` | **Implemented, UI shell only** | `tkinter` + Win32 always-on-top bar + click-through glass overlay + `Esc×2` + `Ctrl+Shift+Space`. **Not the agent itself** — merely calls the backend API. |
| **Browser Automation** | `aura_core/os_adapter/windows.py` | **Missing** | Previously only ran `webbrowser.open(url)` — could NOT inspect DOM, search, read pages, compare results, or verify page titles/URLs. |
| **Live Research & Report Generation** | *(none)* | **Missing** | `NET arxiv: 200` and `NET pypi: 200` confirmed live, yet AURA had no real multi-source scholarly search + comparison + verified file-write workflow. |
| **Spreadsheet / Excel Execution** | *(none)* | **Missing** | No workbook read/clean/chart/save engine existed. |
| **Full-Duplex Voice & Cloning** | `apps/web/src/hooks/useVoice.ts` | **Basic browser STT/TTS only** | Uses browser Web Speech API (`SpeechRecognition` + `speechSynthesis`). No `faster-whisper` / `Piper` / `Kokoro` streaming or consent-based voice profile cloning yet. |
