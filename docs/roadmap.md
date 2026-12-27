# AURA Roadmap & Honest Status

| Milestone | Scope | Current Status |
|---|---|---|
| M1 — Engineering Foundation | Monorepo, FastAPI, React+TS, Ollama adapter, schemas, health | **Implemented & verified** |
| M2 — Hybrid Model Gateway | Local Ollama + OpenAI-compat/Anthropic/Gemini adapters, privacy router | **Implemented (cloud inactive without keys + opt-in)** |
| M3 — Claim Extraction | Atomic claims, 14-type classifier, LLM + deterministic fallback | **Implemented** |
| M4 — Evidence Engine | TXT/MD/PDF ingestion, page/chunk provenance, lexical BM25 retrieval | **Implemented (embeddings & OCR planned)** |
| M5 — Verification Engine | Safe AST math, Python syntax check, contradiction/context checks, reviser | **Implemented** |
| M6 — Standalone Interface | 10-view React Workbench (Verify, Diagnostics, Code & Agent, MACHINA, Chat, Docs, Taxonomy, Benchmarks, Reports, Models & Privacy) | **Implemented & built** |
| M7 — MCP Integration | Stdio JSON-RPC 2.0 companion server (8 tools sharing core) | **Implemented & unit tested** |
| M8 — Benchmarking & Reliability | 40/500 handcrafted seed dataset + live runner (exact P/R/F1/FPR/FNR) | **Seed implemented (`40/40`); 500-example open-domain set pending** |
| M9 — Windows Intelligence | Read-only WMI/PnP/EventLog camera (HP Victus Code 45 caught live!), GPU/RAM/energy/carbon, network DNS | **Read-only active; automatic kernel driver install intentionally blocked** |
| M10 — Desktop Autonomy | Browser automation, screen awareness, voice, consequence prediction, approval/dry-run/rollback | **Consequence + approval + dry-run/rollback ledger active; voice/browser/screen recording pending** |
| M11 — Mobile Intelligence | Android & iOS platform-restricted adapters | **Planned (not started)** |
| M12 — Universal / MACHINA | 32-domain ontology + CSV/JSON time-series anomaly/drift analyzer | **Ontology + statistical telemetry active; live PLC control unvalidated/planned** |
