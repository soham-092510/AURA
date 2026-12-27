# Software Requirements Specification (SRS)
## AURA — Autonomous Universal Reasoning & Action (v0.1)

**Prepared in accordance with IEEE Std 830-1998 structure**  
**Institution:** Department of Computer Science & Engineering, Bharatiya Vidya Bhavan's Sardar Patel Institute of Technology (S.P.I.T.), Mumbai  
**Project Team:**
- Soham Haridas Gaikwad (Team Leader) — UID: 2024800030
- Sanika Gangane — UID: 2024800031
- Rutuja Kadam — UID: 2024800051

**Version:** 0.1.0  
**Date:** December 2026

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, non-functional, security, interface, and verification requirements for **AURA v0.1**, a local-first, model-independent AI reliability verification, read-only system diagnostics, and human-supervised computer problem-solving platform.

### 1.2 Scope
AURA unifies two connected interfaces over a single core platform:
1. **AURA Standalone One-Chat Application:** A React + TypeScript web interface with a single persistent conversation workspace, voice input/output, instant stop/freeze control, inline approval cards, dynamic workflow traces, and a configurable multi-theme engine (3 appearances, 8 design styles, 10 colour palettes).
2. **AURA Companion (MCP Server & REST API):** A Model Context Protocol (MCP) stdio JSON-RPC 2.0 server exposing 8 read-only verification and diagnostic tools alongside a provider-independent FastAPI REST API.

Out-of-scope for v0.1 (explicitly documented as future roadmap items): autonomous kernel/driver installation, silent registry modification, native OS system-tray packaging (Tauri/Electron), personal voice cloning synthesis, live email OAuth connectors, and physical industrial PLC control.

### 1.3 Definitions, Acronyms, and Abbreviations
- **API:** Application Programming Interface
- **ASN:** Autonomous System Number
- **CIM / WMI:** Common Information Model / Windows Management Instrumentation
- **DFD:** Data Flow Diagram
- **DPAPI:** Windows Data Protection Application Programming Interface
- **LLM:** Large Language Model
- **MCP:** Model Context Protocol
- **NLI:** Natural Language Inference
- **PnP:** Plug and Play
- **RAG:** Retrieval-Augmented Generation
- **RMMM:** Risk Mitigation, Monitoring, and Management
- **SCI:** Software Carbon Intensity
- **SMART:** Self-Monitoring, Analysis, and Reporting Technology

---

## 2. Overall Description

### 2.1 Product Perspective
AURA operates as a modular, local-first client-server architecture:
- **Frontend (`apps/web`):** Vite-bundled React 19 + TypeScript application communicating strictly over `/api/v1` REST endpoints.
- **Backend (`services/api` + `aura_core`):** FastAPI ASGI server orchestrating the dual execution path (AI reasoning path vs. deterministic tool path).
- **Persistence (`data/local/aura.db`):** SQLite database storing conversations, agent tasks, uploaded documents, verification reports, diagnostic sessions, device profile, audit logs, and non-secret provider metadata.
- **Credential Vault (`data/local/credentials.dpapi.json`):** Separate Windows DPAPI-encrypted blob store isolated from SQLite, logs, browser `localStorage`, and version control.
- **Local Model Runtime:** Ollama (`127.0.0.1:11434`, accessed with `trust_env=False` to bypass loopback proxies).

### 2.2 User Classes and Characteristics
- **Everyday Laptop User (Non-Technical):** Interacts naturally via plain-English chat or voice to diagnose slowness, camera issues, Wi-Fi/ISP, Bluetooth, SSD, and battery without needing PowerShell or device-driver knowledge.
- **Developer / Technical Evaluator:** Uses code AST/traceback diagnostics, agent-trace auditing, prompt-injection scanning, MCP integration, and expandable raw JSON execution traces.
- **Academic Reviewer / Auditor:** Evaluates reproducible test suites, seed benchmark metrics, structured risk mitigation records, and honest failure reporting.

### 2.3 Operating Environment
- **Verified Development Host:** HP Victus 15-fa0xxx, Windows 11 Home Single Language (Build 26200), Intel Core i5-12450H (8C/12T), 15.68 GB RAM, NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB VRAM), Python 3.10.11, Node.js v22.19.0.
- **Cross-Platform Design:** `OSAdapter` abstraction provides a live `WindowsAdapter` and explicit non-fabricating stubs for macOS and Linux.

### 2.4 Design and Implementation Constraints
1. **Strict Local-First Privacy:** Local execution is the default. Cloud LLM providers remain `OFF` until the user explicitly enters an API key and toggles the provider `ON`.
2. **No Secret Leakage:** API keys must never appear in SQLite, HTTP URL query parameters (use headers such as `x-goog-api-key`), structured logs, error responses, browser storage, or Git history.
3. **No Arbitrary Command Execution:** Diagnostic scripts are fixed, internal, read-only PowerShell/CIM snippets; application launches are restricted to an explicit allowlist.
4. **Disk Hygiene:** Virtual environments, package caches, temp files, and databases are stored on `D:` when `C:` free space is constrained.

---

## 3. Specific Functional Requirements

### 3.1 AI Reliability & Verification Engine
- **FR-01 (Claim Extraction):** Decompose input text into atomic claims with unique identifiers and source references.
- **FR-02 (Claim Classification):** Classify claims across factual, numerical, mathematical, historical, temporal, logical, causal, programming, API, document-derived, opinion, prediction, and unverifiable types.
- **FR-03 (Deterministic Checks):** Evaluate arithmetic, function-call equalities, and Python syntax via AST without relying on an LLM.
- **FR-04 (Document Provenance):** Ingest `.txt`, `.md`, and `.pdf` files with SHA-256 hashes, page numbers, character offsets, and chunk indices.
- **FR-05 (Verification Statuses):** Assign exactly one structured status per claim: `SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, `CONTEXT_CONFLICT`, `UNVERIFIABLE`, or `NOT_APPLICABLE`.
- **FR-06 (Response Revision):** Preserve supported claims, correct contradicted claims, qualify uncertain claims, and avoid introducing unsupported claims.

### 3.2 Hybrid Model Gateway & Provider Plugin Manager
- **FR-07 (Multi-Provider Support):** Support Ollama, OpenAI, Anthropic Claude, Google Gemini, OpenRouter, and custom OpenAI-compatible endpoints behind a common `LLMProvider` interface.
- **FR-08 (Secure Key Storage):** Encrypt user-provided keys using Windows DPAPI (`CryptProtectData`); return only masked previews.
- **FR-09 (4-Stage Real Connection Test):** Validate (1) credential presence, (2) authentication and model discovery, (3) selected model availability, and (4) a live tiny generation request. Mark `connected_working` **only** after readable text generation succeeds.
- **FR-10 (Structured Error Reporting):** Classify failures into `invalid_credentials`, `unsupported_model`, `rate_limited`, `quota_billing`, `timeout`, `network_error`, `malformed_response`, `provider_unavailable`, or `bad_request` with HTTP status, redacted message, retryability flag, and suggested resolution.
- **FR-11 (Bounded Retries & Fallback):** Retry only transient retryable failures (`429` rate limit, `5xx`, timeout). Fall back across enabled healthy providers and disclose which fallback model generated the response.

### 3.3 Autonomous Head Agent & Honest Verification
- **FR-12 (One-Chat Interface):** Process text, voice, file attachments, diagnostics, verification, and approvals within a single persistent conversation workspace.
- **FR-13 (Dual Execution Path):** Ensure deterministic diagnostics (laptop specs, camera, Wi-Fi, ISP, Bluetooth, SSD SMART, RAM processes, battery health, code AST) execute independently even when all AI models are disabled or unreachable.
- **FR-14 (Contextual Follow-Up Resolution):** Track recent conversation topic so follow-up phrases (e.g., *"have you solved my camera?"*, *"check again"*, *"why isn't Gemini working?"*) trigger fresh live verification instead of repeating canned answers or misrouting to laptop specs.
- **FR-15 (Human Approval Gate):** Pause consequential actions (creating folders/files, launching apps, uninstall reviews) with an inline `ApprovalCard` stating what will change, why, possible consequences, and reversibility.
- **FR-16 (Objective Post-Action Verification):** Separate `ACTION_COMPLETED` (e.g., app launched) from `RESOLVED_VERIFIED`. Re-run `collect_camera_diagnostics()` automatically after a camera-repair approval action and report `PARTIALLY_RESOLVED` (`verified=false`) if Error 45 persists.
- **FR-17 (Immediate Interruption):** Support instant zero-LLM `STOP` / `FREEZE` interception via both voice and typed commands with a 1.0-second visual freeze confirmation and explicit resume control.

### 3.4 Deep Read-Only System Diagnostics
- **FR-18 (Camera Diagnostics):** Enumerate PnP camera devices, Problem codes (including Error 45 / `Present: false`), drivers, Windows services (`camsvc`, `FrameServer`, `FrameServerMonitor`), privacy consent keys, and event logs.
- **FR-19 (Wi-Fi & Disclosed ISP Lookup):** Inspect adapter chipset, driver, SSID, radio type, band, channel, signal %, Rx/Tx link speed, gateway, DHCP, and DNS without reading saved Wi-Fi passwords. Optionally query `ipinfo.io/json` (P3) when explicitly asked who supplies the internet, clearly distinguishing adapter vendor from ISP/ASN.
- **FR-20 (Bluetooth & Storage Health):** Inspect Bluetooth adapters, drivers, `bthserv`/`BTAGService`, paired endpoints, physical disk SMART counters (wear, temperature, power-on hours, R/W errors), and battery design vs. full-charge capacity.
- **FR-21 (Software, Agent-Trace & Telemetry Engines):** Provide static Python AST inspection, traceback hints, agent tool-trace auditing, heuristic prompt-injection scanning, and MACHINA CSV/JSON anomaly detection.

### 3.5 Companion MCP Server
- **FR-22 (MCP Integration):** Expose 8 stdio JSON-RPC 2.0 tools allowing external MCP-compatible hosts to invoke AURA's verification and read-only diagnostic capabilities explicitly.

---

## 4. Non-Functional Requirements

| ID | Category | Requirement | Verified Status (v0.1) |
|---|---|---|---|
| NFR-01 | Reliability | Automated unit, integration, and security test pass rate = 100% | 64/64 tests passed (`pytest`) |
| NFR-02 | Code Quality | Zero lint errors on Python backend & tests | `ruff check`: All checks passed |
| NFR-03 | Type Safety | Zero TypeScript errors and clean production bundle | `tsc --noEmit` & `vite build` exit 0 |
| NFR-04 | Security | Zero raw secrets in SQLite, logs, URLs, browser storage, or Git | Verified via unit tests + secret scan |
| NFR-05 | Honesty | Zero simulated hardware fixes or fake `Connected` badges | Enforced via 4-stage test & Error 45 re-check |
| NFR-06 | Latency | Live Gemini generation < 3 s (typical Lite model) | Measured: 930–1,495 ms (`gemini-3.5-flash-lite`) |
| NFR-07 | Accessibility | Respect `prefers-reduced-motion`, visible focus, responsive layouts | Implemented across 390px–1440px+ viewports |
| NFR-08 | Maintainability | Clean modular separation across 129 source/test/doc files | 16,971+ lines cleanly organized |

---

## 5. External Interface Requirements
- **User Interface:** Responsive React web app served at `http://127.0.0.1:5173`.
- **REST API:** FastAPI OpenAPI 3.1 service at `http://127.0.0.1:8010` (`/docs`, `/api/v1/*`).
- **MCP Interface:** `services/mcp/server.py` over stdin/stdout JSON-RPC 2.0.
- **External Network Interfaces (Opt-in):** Configured LLM provider APIs over HTTPS; `ipinfo.io/json` solely for explicit ISP lookup requests; public documentation URLs on user request.

---

## 6. Verification & Acceptance Traceability

| Requirement Group | Test / Evidence File | Outcome |
|---|---|---|
| Claim Extraction & Deterministic Checks | `tests/unit/test_claim_extraction_and_classification.py`, `test_deterministic_checks.py` | Verified |
| Retrieval, Router & Privacy Policy | `tests/unit/test_knowledge_retrieval.py`, `test_model_router_privacy.py` | Verified |
| Platform Engines & Security | `tests/unit/test_platform_engines.py`, `tests/security/test_security.py` | Verified |
| DPAPI Vault & Provider API | `tests/integration/test_providers_and_routing.py` | Verified |
| Gemini Structured Errors, Fallback & Honest Camera Check | `tests/integration/test_bug_fixes_gemini_and_verification.py` | Verified |
| Live Real Gemini Generation | `gemini-3.5-flash-lite` via DPAPI key | HTTP 200 (930–1,347 ms) |
| Seed Reliability Benchmark | `evaluation/run_benchmark.py` (40-item handcrafted seed) | 40/40 (disclosed as seed set) |
