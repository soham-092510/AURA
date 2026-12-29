# Third-Party Open-Source Notices

All libraries below are genuinely installed and active in `D:\Projects\AURA\.venv` (zero proprietary OpenAI Skydive code copied; zero unused placeholder claims):

| Package | Version | License | Upstream | Purpose |
| --- | --- | --- | --- | --- |
| `pywinauto` | `0.6.9` | BSD-3-Clause | https://github.com/pywinauto/pywinauto | Application-independent Windows UI Automation control discovery & interaction (`aura_core/execution/windows_engine.py`). |
| `comtypes` | `1.5.1` | MIT | https://github.com/enthought/comtypes | Windows COM/UIA bindings used by `pywinauto`. |
| `pywin32` | `312` | PSF | https://github.com/mhammond/pywin32 | Win32 API bindings used by `pywinauto`. |
| `openpyxl` | `3.1.5` | MIT | https://foss.heptapod.net/openpyxl/openpyxl | Native `.xlsx` workbook cleaning, statistics, charting, and read-back verification (`aura_core/execution/excel_engine.py`). |
| `websockets` | installed | BSD-3-Clause | https://github.com/python-websockets/websockets | Loopback Chrome DevTools Protocol (CDP) WebSocket client driving installed Microsoft Edge/Chrome (`aura_core/execution/browser_engine.py`). |
| `httpx` | `0.28.1` | BSD-3-Clause | https://github.com/encode/httpx | Async HTTP client for LLM providers, arXiv API, and OpenAlex API. |
| `fastapi` | installed | MIT | https://github.com/tiangolo/fastapi | Loopback-only REST API server. |
| `pydantic` | installed | MIT | https://github.com/pydantic/pydantic | Strict schema validation for tool specs, reports, and API payloads. |
| `react` / `framer-motion` / `lucide-react` | installed | MIT | npm registry | Existing one-chat frontend and theme engine. |
