# Open-Source Candidate Evaluation & Integration Matrix

| Candidate | Category | License | Actual Status | Rationale |
| --- | --- | --- | --- | --- |
| **pywinauto (`0.6.9`)** | Native Windows UIA | BSD-3-Clause | **INTEGRATED & TESTED** | Works on ordinary Windows apps (Notepad, Calculator, Explorer, etc.) using semantic UIA `invoke()` / `set_edit_text()` without hardcoded per-app scripts. |
| **Native Edge/Chrome CDP (`websockets`)** | Browser DOM / CDP | BSD-3-Clause | **INTEGRATED & TESTED LIVE** | Reuses installed `msedge.exe` (0 MB extra Chromium download on `C:` which only has `1.8 GB` free); real DOM extraction verified on `docs.python.org/3/`. |
| **openpyxl (`3.1.5`)** | Excel `.xlsx` execution | MIT | **INTEGRATED & TESTED** | Native workbook clean/stats/chart/save/verify without requiring Excel COM macros. |
| **arXiv Atom API + OpenAlex API** | Live scholarly research | Public / CC0 | **INTEGRATED & TESTED LIVE** | Zero-key live paper retrieval & grounded comparison report writer verified on `world_models_robotics.md` (`4,735 bytes`, all 5 URLs verified on disk). |
| **Playwright (`playwright-python`)** | Browser high-level wrapper | Apache-2.0 | **Deferred (replaced by CDP)** | `42.9 MB` wheel stalled on current hotspot; native Edge CDP achieved real verified DOM control with zero extra download. |
| **Browser Use / Stagehand / Skyvern** | High-level browser agents | MIT / Apache-2.0 | **Evaluated (deferred)** | Heavy token loops; direct CDP adapter under AURA's orchestrator is faster and strictly security-gated. |
| **OmniParser / UI-TARS** | Visual grounding models | MIT / Apache-2.0 | **Evaluated (deferred)** | Multi-GB GPU weights; keep `pywinauto` UIA + Gemini Vision while `C:` has `1.8 GB` free. |
| **faster-whisper / Piper / Kokoro** | Local streaming STT/TTS | MIT / Apache-2.0 | **Evaluated (deferred)** | Phase 6 voice upgrade once weight cache is strictly scoped to `D:\caches\`. |
| **OpenAI Skydive** | Reference inspiration | Proprietary | **NOT copied** | Benchmark inspiration only; zero proprietary source or binaries used. |
