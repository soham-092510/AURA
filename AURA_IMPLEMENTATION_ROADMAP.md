# AURA Implementation Roadmap

| Phase | Deliverable | Status |
| --- | --- | --- |
| **Phase 1 — Audit & Foundation** | Full codebase audit (`AURA_CURRENT_STATE.md`, `AURA_GAP_ANALYSIS.md`, `AURA_TARGET_ARCHITECTURE.md`, `AURA_TEST_STRATEGY.md`), verify runtimes & free disk (`C:` 1.8 GB, `D:` 169 GB). | **In progress / Complete** |
| **Phase 2 — Open-Source Integration** | Install & integrate `playwright` (Apache-2.0, Edge channel), `pywinauto` (BSD-3-Clause, UIA backend), and `openpyxl` (MIT) into `D:\Projects\AURA\.venv`; write `third_party/THIRD_PARTY_NOTICES.md` and `INTEGRATION_MATRIX.md`. | **In progress** |
| **Phase 3 — Real Execution Backends** | Build `browser_engine.py` (Playwright Edge), `windows_engine.py` (`pywinauto` app-independent UIA control), `research_engine.py` (live arXiv + OpenAlex → verified Markdown report), `excel_engine.py` (`openpyxl` clean + chart + verify), and extended `safe_files.py` (`read`/`rename`/`move`). | **Next** |
| **Phase 4 — Unified Execution Engine & Orchestrator Wiring** | Wire unified tool schemas, execution timeline traces, and recovery policies into `tool_registry.py`, `orchestrator.py`, and `head_agent.py`. | **Pending** |
| **Phase 5 — Real End-to-End Acceptance Tests** | Run live non-mocked acceptance tests: Playwright Edge navigation/search/extract, `pywinauto` ordinary app interaction (**Calculator** / **Notepad**), live arXiv research → saved & verified `.md` report, `openpyxl` clean + chart → re-open verified `.xlsx`, failure recovery, and security guards. | **Pending** |
| **Phase 6 — Streaming Voice & Consent Voice Cloning (Future)** | Evaluate `faster-whisper`, `Piper`/`Kokoro`, and consent-gated voice profile storage strictly on `D:`. | **Deferred** |
