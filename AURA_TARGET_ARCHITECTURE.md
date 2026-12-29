# AURA Target Architecture — Observe → Plan → Act → Verify → Recover

```text
User (One-Chat Web UI  OR  Native AURA Capsule  OR  MCP Client)
                           │
                           ▼
             FastAPI Backend (127.0.0.1:8010)
                           │
                           ▼
        AuraHeadAgent + Bounded ReAct Orchestrator
     (Gemini rotation / OpenAI / Claude / Ollama fallback)
                           │
                           ▼
     Two-Tier Inline Safety Gate (action_guard.py)
     • Tier 1: Sensitive-window blackout, prompt-injection scan, hotkey allowlist
     • Tier 2: HITL approval for SYSTEM_POWER, DELETE_FILE, SEND_MESSAGE,
               FINANCIAL_SUBMIT, SYSTEM_SETTING, app launches where required
     • Kill switches: Esc×2, >15px mouse takeover, Stop button
                           │
                           ▼
      Unified Execution Engine (aura_core/execution/)
     ┌─────────────────────┼─────────────────────┬────────────────────┐
     ▼                     ▼                     ▼                    ▼
Browser Engine       Windows Engine       Research Engine      Data / File Engine
(Playwright +        (pywinauto UIA       (arXiv + OpenAlex    (safe_files.py +
 Edge/Chrome CDP)     semantic control)    live HTTPS + LLM     openpyxl Excel
                                           report writer)       stats & charts)
     │                     │                     │                    │
     └─────────────────────┴─────────────────────┴────────────────────┘
                           │
                           ▼
       Observation & Post-Action Verification Layer
  (DOM/URL/title check · UIA value/window check · disk read-back SHA-256 ·
   openpyxl re-open check · PnP device re-enumeration · recovery retry)
```

## Storage & Resource Rules
- `C:` has only **1.8 GB free** — all caches, pip downloads, browser profiles, and report artifacts stay strictly on **`D:`** (`D:\caches\`, `D:\Projects\AURA\`).
- Reuse already-installed **Microsoft Edge (`msedge.exe`)** via Playwright `channel="msedge"` (zero duplicate 300 MB browser download).
