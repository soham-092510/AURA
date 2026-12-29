# AURA Gap Analysis — Moving from Diagnostic Assistant to Real Desktop Agent

## Critical Gaps Closing Right Now (This Milestone)

| # | Gap | Root Cause | Fix Being Built Now |
| --- | --- | --- | --- |
| 1 | **No real browser DOM control** | Only called `webbrowser.open(url)`; no Playwright/CDP backend. | Integrate **Playwright** (Apache-2.0) driving already-installed **Microsoft Edge (`msedge.exe`)** via `aura_core/execution/browser_engine.py`: navigate, inspect DOM/roles, search, click, extract page text, capture title/URL/screenshot verification. |
| 2 | **No application-independent native Windows control** | Hardcoded app allowlist (`ALLOWLISTED_APPS`) + raw coordinate clicks only. | Integrate **pywinauto** (BSD-3-Clause, `uia` backend) via `aura_core/execution/windows_engine.py`: list open windows, launch any installed Start-Menu/known app with approval, focus window, discover interactive controls semantically, click/invoke, type text, read back control value to verify state changed. |
| 3 | **No real autonomous research + verified report workflow** | Orchestrator had no web/scholarly fetch tool (`capabilities.live_web_search: false`). | Build `aura_core/execution/research_engine.py`: queries real live **arXiv API** & **OpenAlex API** (zero keys required!), extracts real titles/authors/dates/abstracts/URLs, synthesizes grounded comparison via LLM (or deterministic fallback), writes Markdown report to `Documents\AURA Research\`, reads file back and verifies SHA-256 + byte count. |
| 4 | **Incomplete file management tools** | `safe_files.py` lacked `read`, `rename`, and `move/organize` with verification. | Extend `safe_files.py` with `read_safe_text_file`, `rename_safe_entry`, and `move_safe_entry` (strictly scoped to authorised roots, zero overwrite without approval). |
| 5 | **No real spreadsheet/workbook executor** | No `.xlsx` analysis/chart/save engine existed. | Integrate **openpyxl** (MIT) via `aura_core/execution/excel_engine.py`: inspect sheets, clean blank rows/whitespace, compute real column statistics, generate native Excel bar chart, save workbook, and re-open to verify sheet/chart/row counts. |
| 6 | **Unified Observe → Plan → Act → Verify → Recover timeline** | Actions lived inside ad-hoc `if/elif` branches of `head_agent.py`. | Create `aura_core/execution/task_runner.py`: unified tool metadata (`id`, `permission`, `risk_category`, `timeout_s`, `cancellable`, `verify`, `recovery_hint`), real step states (`PENDING` → `RUNNING` → `COMPLETED`/`FAILED`/`CANCELLED`/`VERIFIED`), and real retries/recovery. |

## Honest Deferred Gaps (Require Larger Infra / Hardware)
- **Full-duplex local streaming voice (`faster-whisper` + `Piper`/`Kokoro` + consent-based voice cloning):** Defer until disk space on `C:` (`1.8 GB` free) is managed and large model weights are strictly directed to `D:`.
- **Continuous 30 fps WebRTC video streaming / OS-level Desktop Duplication DXGI:** Defer until native execution backends above pass real acceptance tests.
- **Unattended destructive/financial/email actions:** Intentionally stay HITL approval-gated by design.
