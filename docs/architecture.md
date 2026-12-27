# AURA v0.1 Architecture

## Shared Core, Two Connected Products

```text
React + TypeScript Web Workbench (apps/web)   MCP Companion Server (services/mcp/server.py)
                   │                                           │
            FastAPI REST API (services/api)                    │
                   └──────────────────┬────────────────────────┘
                                      ▼
                     aura_core (provider-independent)
        ┌───────────────────┬──────────────────┬──────────────────┐
        │   ModelGateway    │  Reliability     │  Knowledge &     │
        │  + ModelRouter    │  Pipeline        │  SQLite Store    │
        │ (Ollama / Cloud*) │ (Extract, Check, │ (.txt/.md/.pdf,  │
        │                   │  Verdict, Revise)│  Audit, Reports) │
        └───────────────────┴──────────────────┴──────────────────┘
```

*Cloud provider adapter (`openai_compat.py`) is inactive by default (`AURA_ALLOW_CLOUD_MODELS=false`).

## Implemented Vertical Slice

`USER INPUT → MODEL GATEWAY (optional LLM extraction) → CLAIM CLASSIFICATION → EVIDENCE RETRIEVAL (inline context + SQLite chunks + conversation history) → DETERMINISTIC CHECKS (AST math + Python ast.parse) → VERDICT ENGINE → RESPONSE REVISER → REPORT PERSISTENCE → FRONTEND DISPLAY`

## Verification Statuses

- `SUPPORTED` — verified deterministically or strongly matched by supplied/uploaded evidence.
- `CONTRADICTED` — conflicts with deterministic calculation, syntax parsing, context, or uploaded document.
- `CONTEXT_CONFLICT` — contradicts earlier statements in supplied `conversation_history`.
- `INSUFFICIENT_EVIDENCE` — no deterministic check or matching evidence source available (never treated as true).
- `UNVERIFIABLE` — future predictions or statements not testable against present evidence.
- `NOT_APPLICABLE` — subjective opinions.

## Hardware Baseline Measured (2026-12-27)

- OS: Windows 11 Home Single Language (Build 26200)
- CPU: 12th Gen Intel Core i5-12450H (8C / 12T)
- RAM: ~15.7 GB total (~0.73 GB free at inspection time — watch memory pressure)
- GPU: NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB VRAM)
- Local runtime: Ollama 0.40.25 with `qwen2.5-coder:3b` (1.9 GB)
- Storage note: `C:` had only ~6.87 GB free; venv, caches, SQLite DB, and uploads are kept on `D:`.
