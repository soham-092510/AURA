# AURA — Autonomous Universal Reasoning & Action (v0.1)

AURA is a local-first, model-independent AI reliability and universal problem-solving platform.

**v0.1 Milestone Scope:** AI Reliability Foundation — decomposing AI-generated responses into atomic claims, verifying them against deterministic tools and grounded local evidence (`.txt`, `.md`, `.pdf`, supplied context, conversation history), producing honest uncertainty-preserving verdicts, persisting audit reports in SQLite, and exposing the same core pipeline via both a **FastAPI + React Workbench** and an **MCP Companion stdio server**.

> **Honesty & Limitations:** AURA v0.1 does **not** include live web search, OCR for image-only PDFs, Windows device/driver repair agents, browser automation, voice, or screen recording. Those are future roadmap milestones documented in [docs/roadmap.md](docs/roadmap.md). Absence of contradicting evidence is **never** treated as proof that a claim is true.

## Quick Start (Windows PowerShell)

```powershell
# 1. Copy environment config (local-first defaults)
Copy-Item .env.example .env

# 2. Setup venv + frontend dependencies (uses D: caches when configured)
.\scripts\setup.ps1

# 3. Run backend + frontend dev servers
.\scripts\start.ps1
```

- Web Workbench: `http://127.0.0.1:5173`
- FastAPI Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`

## Running Tests

```powershell
.\scripts\test.ps1
```

## Connecting as an MCP Companion Server (stdio)

Point an MCP-compatible host (e.g., Claude Desktop / Cursor) at:

```json
{
  "mcpServers": {
    "aura-companion": {
      "command": "D:\\Projects\\AURA\\.venv\\Scripts\\python.exe",
      "args": ["-m", "services.mcp.server"],
      "cwd": "D:\\Projects\\AURA"
    }
  }
}
```

> Note: An MCP server cannot automatically intercept or modify responses inside an external LLM; hosts must explicitly invoke `verify_claims`, `verify_calculation`, or `verify_python_syntax`.

## Documentation

- [Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [Security & Privacy](docs/security.md)
- [Roadmap & Status](docs/roadmap.md)
