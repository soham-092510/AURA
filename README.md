<div align="center">

<img src="docs/diagrams/readme_header.svg" alt="AURA — Autonomous Universal Reasoning & Action" width="100%" />

<br/><br/>

[![Python](https://img.shields.io/badge/Python-3.10.11-1d4ed8?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-0f766e?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-TypeScript-334155?style=for-the-badge&logo=react&logoColor=61dafb)](https://react.dev/)
[![MCP](https://img.shields.io/badge/MCP-JSON--RPC%202.0-4338ca?style=for-the-badge)](https://modelcontextprotocol.io/)
[![Tests](https://img.shields.io/badge/Pytest-109%20Passed-15803d?style=for-the-badge)](#verification-and-benchmark-results)
[![Auth](https://img.shields.io/badge/Auth-Loopback%20X--AURA--Token-0f766e?style=for-the-badge)](#security-privacy-and-key-storage-architecture)
[![Warm%20CDP](https://img.shields.io/badge/Warm%20CDP-66.8ms%20p50-1d4ed8?style=for-the-badge)](#verification-and-benchmark-results)
[![Ruff](https://img.shields.io/badge/Ruff-Clean-15803d?style=for-the-badge)](#verification-and-benchmark-results)
[![License](https://img.shields.io/badge/License-MIT-0f172a?style=for-the-badge)](LICENSE)

<br/>

**[Overview](#executive-summary)** &nbsp;|&nbsp;
**[Screenshots](#live-application-screenshots)** &nbsp;|&nbsp;
**[Architecture](#system-architecture)** &nbsp;|&nbsp;
**[Diagrams](#software-engineering-diagrams)** &nbsp;|&nbsp;
**[File Guide](#complete-folder-and-file-guide)** &nbsp;|&nbsp;
**[Research Paper](#documentation-and-research-paper-suite)** &nbsp;|&nbsp;
**[Quick Start](#quick-start-guide)**

</div>

---

<p align="center">
  <img src="docs/diagrams/readme_metrics_strip.svg" alt="AURA Verified Engineering Metrics" width="100%" />
</p>

<br/>

<p align="center">
  <img src="docs/diagrams/aura_architecture_hero.jpg" alt="AURA Conceptual Architecture Hero" width="96%" />
</p>

> [!IMPORTANT]
> **Core Reliability Guarantee:** AURA separates the optional LLM reasoning path from its independent deterministic diagnostic engine. Hardware checks (camera, Wi-Fi, Bluetooth, SMART, battery, GPU) continue working even when every cloud and local AI model is turned `OFF`, and AURA never reports a problem as fixed solely because an application opened.

---

## Project Team

Department of Computer Science & Engineering, Bharatiya Vidya Bhavan's Sardar Patel Institute of Technology (S.P.I.T.), Autonomous Institute Affiliated to University of Mumbai, Mumbai, Maharashtra, India.

| Role | Name | UID |
|---|---|---|
| Team Leader | Soham Haridas Gaikwad | 2024800030 |
| Team Member | Sanika Gangane | 2024800031 |
| Team Member | Rutuja Kadam | 2024800051 |

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [Implementation Status and Honesty Policy](#implementation-status-and-honesty-policy)
3. [Live Application Screenshots](#live-application-screenshots)
4. [System Architecture](#system-architecture)
5. [Software Engineering Diagrams (DFD, UML, ER, State Machine)](#software-engineering-diagrams)
6. [Complete Folder and File Guide](#complete-folder-and-file-guide)
7. [Documentation and Research Paper Suite](#documentation-and-research-paper-suite)
8. [Verification and Benchmark Results](#verification-and-benchmark-results)
9. [Security, Privacy, and Key Storage Architecture](#security-privacy-and-key-storage-architecture)
10. [API Endpoints and MCP Tools](#api-endpoints-and-mcp-tools)
11. [Quick Start Guide](#quick-start-guide)
12. [Roadmap and Known Limitations](#roadmap-and-known-limitations)
13. [License](#license)

---

## Executive Summary

Modern AI assistants often suffer from three practical reliability failures when used for real work and troubleshooting:

1. **Unverified Outputs:** Language models generate fabricated citations, arithmetic mistakes, and document contradictions while speaking with high confidence.
2. **Fragile Model Coupling:** If a cloud API key fails, hits a rate limit, or points to a retired model ID, the entire assistant stops working—even for local diagnostic checks that require zero AI model calls.
3. **Action-Objective Confusion:** Agents frequently report "Done and verified" merely because they launched an application such as Windows Device Manager, without checking whether the user's actual hardware problem was resolved.

**AURA** solves these problems through a unified **dual-path architecture** delivered behind one simple chat interface (plus an MCP server for external AI tools):

- **AI Reasoning Path (Optional & Swappable):** Connects **Ollama** (local, private, enabled by default), **OpenAI**, **Anthropic Claude**, **Google Gemini**, **OpenRouter**, and custom **OpenAI-compatible** endpoints. User API keys are encrypted locally via **Windows DPAPI** (`CryptProtectData`) outside SQLite and browser storage. A **4-stage real connection test** verifies credentials, model discovery, model availability, and a live text generation call before marking any provider **Connected & Working**.
- **Deterministic Tool Path (Independent of LLMs):** Executes atomic claim verification, arithmetic and Python AST checks, document provenance retrieval, read-only Windows diagnostics (camera PnP, Wi-Fi chipset, explicitly disclosed external ISP/ASN lookup, Bluetooth, disk SMART reliability counters, battery design vs. full-charge capacity, GPU temperature/VRAM), and allowlisted human-approved actions—even when every LLM plugin is turned `OFF`.
- **Honest Verification Loop:** Separates action execution (`ACTION_COMPLETED`) from objective problem resolution (`PARTIALLY_RESOLVED` vs. `RESOLVED_VERIFIED`). After opening Device Manager and Camera Settings on a camera **Error 45** case, AURA automatically re-enumerates the camera hardware and honestly reports whether the issue remains unresolved.

---

## Implementation Status and Honesty Policy

AURA strictly distinguishes what is **implemented and tested** from what remains **future work**:

| Capability | Status | Verification Note |
|---|---|---|
| One-Chat Web UI with Persistent History Sidebar | Implemented & Tested | React + TypeScript + SQLite persistence |
| Multi-Theme Engine (3 Appearances x 8 Styles x 10 Palettes) | Implemented & Tested | 240 theme combinations persisted locally |
| Two-Way Voice Input/Output + Live Mode + Instant STOP Freeze | Implemented & Tested | Browser Web Speech API + 1.0s FreezeOverlay |
| DPAPI-Protected 6-Provider Plugin Manager + 4-Stage Gen Test | Implemented & Tested | Verified live on `gemini-3.5-flash-lite` (930–1,495 ms) |
| Structured HTTP Error Classification + Provider Fallback | Implemented & Tested | Tested via mocked 401/404/429/timeout/malformed suite |
| Claim Extraction, Math/AST Checks & Document Provenance | Implemented & Tested | `.txt`, `.md`, `.pdf` ingestion + 6-state verdicts |
| Deep Read-Only Windows Diagnostics (Camera, Wi-Fi, BT, SMART, Battery, GPU) | Implemented & Tested | Verified on HP Victus 15-fa0xxx (Windows 11 Build 26200) |
| Disclosed External ISP/ASN Lookup (`ipinfo.io/json`, P3) | Implemented & Tested | Separates adapter vendor from public IP/ASN holder |
| Honest Post-Action Camera Re-Verification | Implemented & Tested | Never claims fixed when Error 45 persists |
| Software AST/Traceback, Agent-Trace, Prompt-Injection & MACHINA Engines | Implemented & Tested | Deterministic read-only analysis |
| Companion MCP Stdio Server (JSON-RPC 2.0, 8 tools) | Implemented & Tested | Explicit tool invocation only |
| macOS & Linux Adapters | Stubs Only | Honest non-fabricating placeholders awaiting hardware |
| Personal Voice Cloning ("My Voice") | Roadmap | Requires encrypted local/consent-gated neural TTS engine |
| Native Windows System Tray / Floating Window | Roadmap | Requires Tauri or Electron desktop packaging |
| Direct Live Email OAuth Integration | Roadmap | Honestly reports no email account connected |
| Per-Launch Loopback API Auth (`X-AURA-Token`, `icacls` owner-only) | Implemented & Verified | All non-public `/api/*` routes return `401` without token; Vite injects server-side |
| Protected Parallel & Cached `GET /api/v1/system/health` | Implemented & Verified | DB, auth, vault, disk preflight, Ollama TTL cache, providers, and engines (`33.99 ms` p50) |
| Warm Reusable Edge CDP Session (`WarmCDPSession`) | Implemented & Verified | `66.75 ms` p50 local nav (~16.8x faster vs. cold); `0.81 ms` p50 warm JS eval |
| Adaptive Desktop Perception Core (`aura_core/perception/`) | Implemented & Verified | `AdaptiveFrameScheduler`, 720p pure-stdlib `FrameDiffDetector` (`0.26 ms` p50), DPI mapper |
| `pywinauto` UIA Engine + Short-TTL Cache | Implemented & Verified* | Instant cached reads (`0.001 ms` p50) invalidated on UI action (*0 windows in bg shell) |
| Durable SQLite Persistent Task Memory (18 States) | Implemented & Verified | Transactional WAL `synchronous=FULL`, idempotency keys, opt-in HKCU startup (OFF) |
| Deterministic Windows Power Control Engine | Implemented & Verified | Offline `shutdown`/`restart`/`sleep`/`hibernate`/`sign_out`/`cancel` with explicit approval |
| Repo-Grounded Antigravity Prompt Generator | Implemented & Verified | Reads local repo/git state and stores prompt history in SQLite |
| Native Always-On-Top `AURA Capsule` Overlay | Implemented (GUI Untested) | Pure-stdlib `tkinter` + Win32 click-through glass overlay with `X-AURA-Token` support |
| Live Research (`arXiv`/`OpenAlex`) & Excel (`openpyxl`) Engines | Implemented & Verified | Real HTTP research report generation and workbook clean/chart/re-open verification |
| Continuous DXGI / WGC Screen Capture (`dxcam` / `windows-capture`) | Not Installed | Optional native packages absent in venv; `gdi_bitblt` unverified in isolated bg shell |
| Streaming Voice ASR/TTS & Barge-In (`faster_whisper` / `sounddevice`) | Not Implemented | Optional audio packages absent in venv; browser Web Speech API active in web UI |
| External Repo Cloning (Freefall, openSkydive, HCU, agent-desktop) | Blocked in Sandbox | Outbound `git` TLS hit `SEC_E_UNTRUSTED_ROOT` |

<p align="center"><img src="docs/diagrams/readme_divider.svg" alt="" width="100%" /></p>

## Live Application Screenshots

All screenshots below are live captures from the running AURA application at `http://127.0.0.1:5173`.

<table>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>1. One-Chat Workspace (Aurora Glassmorphism)</strong></p>
      <img src="docs/screenshots/01_home_one_chat.png" alt="AURA One-Chat Home Screen" width="100%" />
      <p><sub>Animated <code>AuraOrb</code>, persistent ChatGPT-style history sidebar, voice controls, autonomy pill, and starter prompts.</sub></p>
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>2. Camera Error 45 Diagnosis &amp; Option Matrix</strong></p>
      <img src="docs/screenshots/02_camera_error45_comparison.png" alt="Camera Error 45 Diagnosis and Comparing Options" width="100%" />
      <p><sub>Live PnP detection of <code>Problem: 45</code> (<code>Present: false</code>) with risk, reversibility, time, and cost comparison.</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>3. Honest Follow-Up &amp; Inline Approval Card</strong></p>
      <img src="docs/screenshots/03_camera_approval_card.png" alt="Honest Error 45 Follow-Up and Approval Card" width="100%" />
      <p><sub>Explains the hardware limit honestly and requests explicit user approval before opening Device Manager and Camera Settings.</sub></p>
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>4. Instant STOP / 1.0-Second Safety Freeze Overlay</strong></p>
      <img src="docs/screenshots/04_freeze_interrupt_overlay.png" alt="Instant Freeze Safety Overlay" width="100%" />
      <p><sub>Priority zero-LLM interruption overlay triggered by voice or typed <code>STOP</code>, pausing execution until resumed.</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>5. AI Models &amp; API Key Plugins (Windows DPAPI)</strong></p>
      <img src="docs/screenshots/05_models_keys_plugins.png" alt="AI Models and API Key Plugins Modal" width="100%" />
      <p><sub>Six swappable LLM plugins with official key links, <code>ON</code>/<code>OFF</code> toggles, DPAPI encryption banner, and 4-stage live test.</sub></p>
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>6. Theme Studio (240 Combinations)</strong></p>
      <img src="docs/screenshots/06_theme_studio.png" alt="AURA Theme Studio Modal" width="100%" />
      <p><sub>Instant live preview across 3 appearances, 8 design styles, 10 colour palettes, motion intensity, and layout density.</sub></p>
    </td>
  </tr>
</table>

<p align="center"><img src="docs/diagrams/readme_divider.svg" alt="" width="100%" /></p>

## System Architecture

AURA separates concerns across five distinct planes so that AI reasoning failures, network errors, or low memory never compromise deterministic diagnostics, security boundaries, or honest task state reporting.

![AURA Five-Plane System Architecture](docs/diagrams/system_architecture.png)

```mermaid
flowchart LR
    U["User (Text / Voice)"] --> I["Interrupt & Intent Router"]
    I -- "STOP / Freeze" --> F["Zero-LLM 1.0s Freeze"]
    I -- "Diagnostics / Math / Code" --> T["Deterministic Tool Path"]
    I -- "Open-Ended Query" --> P["Provider Plugin Manager"]
    P --> G["DPAPI Vault + 4-Stage Test"]
    P -- "HTTP 404/429/Timeout" --> FB["Healthy Fallback Provider"]
    T --> A["Approval Gate (P0-P5)"]
    A --> V["Objective Re-Verification"]
    V --> R["Honest Status + Evidence Report"]
```

> [!NOTE]
> **How a request moves through AURA:** Priority `STOP` commands never wait for any model. Hardware, Wi-Fi, ISP, Bluetooth, SSD, battery, RAM, math, and code checks run directly through the deterministic tool path. Open-ended prompts route through enabled healthy LLM plugins with structured HTTP error reporting and fallback disclosure.

<p align="center"><img src="docs/diagrams/readme_divider.svg" alt="" width="100%" /></p>

## Software Engineering Diagrams

All diagrams below were generated deterministically from [docs/diagrams/generate_diagrams.py](docs/diagrams/generate_diagrams.py) as high-resolution PNG assets.

### Data Flow Diagram — Level 0 (Context Diagram)
Shows the external boundary around AURA and every actor, OS interface, MCP host, LLM API, and public network source exchanging data with the platform.

![DFD Level 0 Context Diagram](docs/diagrams/dfd_level0.png)

### Data Flow Diagram — Level 1 (Subsystem Decomposition)
Breaks AURA into processes `P1`–`P6` and data stores `D1`–`D5`, highlighting that raw API keys are isolated exclusively in `D5` (Windows DPAPI Vault).

![DFD Level 1 Subsystem Decomposition](docs/diagrams/dfd_level1.png)

### UML Use Case Diagram
Illustrates actors (`End User`, `Power User / Dev`, `LLM Provider API`, `Windows Host OS`) and 13 platform use cases with `<<include>>` and `<<extend>>` relationships.

![UML Use Case Diagram](docs/diagrams/uml_use_case.png)

### UML Class Diagram
Documents the core backend architecture, orchestrator references, abstract `LLMProvider` and `OSAdapter` hierarchies, concrete provider/OS implementations, and structured `ModelProviderError`.

![UML Class Diagram](docs/diagrams/uml_class.png)

### UML Object Diagram (Live Session Snapshot)
Captures concrete runtime objects measured on the actual **HP Victus 15-fa0xxx** host during verification (`gemini-3.5-flash-lite` at `930.4 ms`, `Error 45`, `Intel(R) Wi-Fi 6E AX211 160MHz`).

![UML Object Diagram Live Snapshot](docs/diagrams/uml_object.png)

### UML Sequence Diagram (Honest Camera Workflow)
Traces step-by-step message passing showing why opening Device Manager triggers mandatory post-action re-enumeration before reporting `PARTIALLY_RESOLVED`.

![UML Sequence Diagram](docs/diagrams/uml_sequence.png)

### Entity-Relationship (ER) Database Schema
Maps all 10 SQLite tables inside `data/local/aura.db` alongside the separated Windows DPAPI vault file (`credentials.dpapi.json`).

![ER Database Schema](docs/diagrams/er_database_schema.png)

### Task Lifecycle & Honest Verification State Machine
Enforces strict separation between action execution (`ACTION_COMPLETED`), unresolved/partial outcomes (`PARTIALLY_RESOLVED`), confirmed success (`RESOLVED_VERIFIED`), user cancellation (`CANCELLED`), and emergency interruption (`FROZEN`).

![Task Verification State Machine](docs/diagrams/verification_state_machine.png)

<p align="center"><img src="docs/diagrams/readme_divider.svg" alt="" width="100%" /></p>

## Complete Folder and File Guide

Every folder and every source file in the repository is documented below in plain English. Click each section to expand.

<details open>
<summary><strong>Root Directory</strong></summary>

| File / Folder | Importance and Purpose |
|---|---|
| `README.md` | Master project guide covering overview, screenshots, diagrams, file map, setup, benchmarks, team, and license. |
| `LICENSE` | MIT License granting open evaluation and reuse rights with attribution to the project team. |
| `pyproject.toml` | Python project metadata, dependency pins, pytest settings, and Ruff linter rules. |
| `.env.example` | Safe configuration template showing all supported `AURA_*` environment variables (contains zero real secrets). |
| `.gitignore` | Prevents secrets (`.env`, `*.key`, `*.pem`), local databases (`*.db`, `data/local/*`), DPAPI vaults, `.venv`, `node_modules`, and build artifacts from being committed. |
| `AURA_Project_Blueprint.pdf` | Reference project planning specification PDF kept intact at repository root. |
| `AURA — Complete Universal Problem Classification & Architecture Guide.pdf` | Reference universal taxonomy and architecture guide PDF kept intact at repository root. |

</details>

<details>
<summary><strong><code>aura_core/</code> — Core Platform Intelligence (Python)</strong></summary>

| File | Importance and Purpose |
|---|---|
| `aura_core/__init__.py` | Exposes package version (`0.1.0`). |
| `aura_core/config.py` | Pydantic Settings loader enforcing local-first privacy defaults, `D:`-friendly data paths, provider defaults (`gemini-3.5-flash-lite`), and grid carbon factor. |

#### `aura_core/agent/` — Head Agent Orchestrator & Safety Controls

| File | Importance and Purpose |
|---|---|
| `head_agent.py` | Central orchestrator implementing the dual execution path, contextual follow-up resolution, camera/Wi-Fi/ISP/BT/SSD/RAM/battery handlers, structured LLM fallback, inline `ApprovalCard` generation, and mandatory post-action objective re-verification. |
| `interrupt_manager.py` | Zero-LLM priority interrupt controller managing `STOP`/`FREEZE` state, task lifecycle tracking, and 4 autonomy levels (`STRICT`, `GUIDED`, `TRUSTED`, `TURBO`). |
| `safe_files.py` | Scoped file operations (list, search, create folder, create text file) restricted strictly to safe user directories (`Documents`, `Downloads`, `Desktop`) with path-traversal protection. |
| `solutions.py` | Builds evidence-ranked multi-option `SolutionComparison` matrices (risk, reversibility, time, cost, trade-off) for camera, performance, and cross-domain issues. |

#### `aura_core/device/windows/` — Read-Only Hardware & OS Collectors

| File | Importance and Purpose |
|---|---|
| `runner.py` | Safe subprocess wrapper that runs only fixed, internal, read-only PowerShell JSON snippets (never executes arbitrary LLM-generated commands). |
| `camera.py` | Multi-layer camera collector inspecting hardware model, PnP enumeration (`Problem: 45`, `Present: false`), signed drivers, Windows camera services, privacy consent keys, and event logs. |
| `wifi.py` | Deep wireless collector parsing `netsh wlan show interfaces` (chipset, SSID, band, channel, signal %, Rx/Tx link speed), drivers, IP/gateway/DHCP/DNS (never reads saved passwords), plus explicitly disclosed P3 `lookup_public_isp_info()`. |
| `bluetooth.py` | Inspects Bluetooth adapters, drivers, `bthserv`/`BTAGService` statuses, paired endpoints, and device error codes. |
| `network.py` | Checks active network adapters, IPv4 DNS servers, live DNS probe latency, and loopback Ollama reachability. |
| `system_health.py` | Collects OS/CPU/RAM specs, top RAM processes, logical/physical disks, SMART reliability counters (wear, temp, hours, R/W errors), battery design vs. full-charge capacity, `nvidia-smi` GPU telemetry, and explicitly labeled GPU-only energy/carbon estimates. |

#### `aura_core/models/` — Hybrid Model Gateway & Provider Plugins

| File | Importance and Purpose |
|---|---|
| `gateway.py` | Unified async model gateway coordinating local vs. cloud routing, availability checks, and audit logging. |
| `router.py` | Privacy-aware model selection policy enforcing local-first defaults and explicit consent before cloud transmission. |
| `plugin_manager.py` | Manages all 6 provider plugins, DPAPI key integration, `ON`/`OFF` toggles, role priority (`primary`, `fast`, `reasoning`, `fallback`, `general`), and the **4-stage real generation test**. |
| `providers/base.py` | Defines abstract `LLMProvider`, `NormalizedMessage`, `NormalizedLLMResponse`, structured `ModelProviderError`, `redact_secrets()`, and HTTP status classification (`invalid_credentials`, `unsupported_model`, `rate_limited`, `quota_billing`, `timeout`, `network_error`, `malformed_response`). |
| `providers/ollama.py` | Local Ollama adapter using `trust_env=False` so system HTTP proxies never break `127.0.0.1:11434`. |
| `providers/gemini.py` | Google Gemini REST adapter using the `x-goog-api-key` header (zero key in URLs/logs), alternating turn normalization, `/models` discovery, structured errors, and bounded retries. |
| `providers/anthropic.py` | Anthropic Claude Messages API adapter with structured error handling and bounded retries. |
| `providers/openai_compat.py` | Reusable OpenAI-compatible adapter powering OpenAI, OpenRouter, Groq, DeepSeek, Together, LM Studio, and vLLM endpoints. |

#### `aura_core/security/` — Credential Protection & Defence

| File | Importance and Purpose |
|---|---|
| `credentials.py` | Windows DPAPI (`CryptProtectData` / `CryptUnprotectData`) encrypted local credential vault with `mask_key()` masking and thread-safe file locking. |
| `injection.py` | Heuristic prompt-injection scanner flagging suspicious instruction overrides in uploaded or pasted documents. |
| `redaction.py` | Redacts sensitive values (tokens, emails, secrets) before logging or external transmission. |

#### `aura_core/reliability/` — AI Reliability & Verification Pipeline

| File | Importance and Purpose |
|---|---|
| `claim_extractor.py` | Splits AI-generated responses into atomic, independently checkable claims. |
| `claim_classifier.py` | Categorizes each claim (factual, numerical, historical, temporal, mathematical, programming, opinion, prediction, unverifiable). |
| `deterministic_checks.py` | Verifies arithmetic, function-call equalities, and Python syntax via AST without relying on an LLM. |
| `evidence_retriever.py` | Retrieves exact supporting or contradicting passages from indexed user documents while preserving source provenance. |
| `contradiction_checker.py` | Detects conflicts between claims, supplied context, and prior conversation history. |
| `verdict_engine.py` | Combines deterministic checks and evidence into the 6-state verdict system (never treats lack of contradiction as proof). |
| `response_reviser.py` | Rewrites responses to preserve supported claims, fix contradicted claims, and qualify uncertain claims. |
| `pipeline.py` | Coordinates the full extract -> classify -> retrieve -> verify -> revise pipeline and persists reports. |

#### `aura_core/knowledge/`, `memory/`, `diagnostics/`, `execution/`, `safety/`, `os_adapter/`, `schemas/`, `taxonomy/`, `observability/`

| Folder / File | Importance and Purpose |
|---|---|
| `knowledge/chunking.py` | Splits documents into overlapping chunks preserving character offsets and page references. |
| `knowledge/ingestion.py` | Validates uploads, computes SHA-256 checksums, extracts `.txt`/`.md`/`.pdf` text, and persists chunks. |
| `knowledge/retrieval.py` | Performs deterministic lexical keyword scoring over stored chunks. |
| `memory/store.py` | Thread-safe SQLite persistence layer managing all 10 tables in `data/local/aura.db` (zero raw API keys). |
| `diagnostics/schemas.py` | Pydantic models for diagnostic sessions, hypotheses, action plans, and verification outcomes. |
| `diagnostics/engine.py` | Unified diagnostic runner routing camera, health, network, software, agent-trace, and telemetry workflows. |
| `diagnostics/software_diag.py` | Safe static Python AST inspection and exception traceback root-cause hints (never executes user code). |
| `agent_diag.py` | Audits multi-step AI agent traces for loops, missing verification, and risky tool arguments. |
| `diagnostics/machina.py` | Generic CSV/JSON machine-telemetry anomaly detector (threshold and spike analysis). |
| `agent/orchestrator.py` & `tool_registry.py` | Bounded ReAct/reflection middleware and allowlisted typed ACI tool registry. |
| `agent/prompt_engineer.py` | Repo-grounded Antigravity engineering prompt generator with SQLite prompt history. |
| `memory/task_checkpoints.py` | 18-state SQLite WAL persistent task engine with idempotency keys, fresh post-restart approvals, and opt-in HKCU startup resume. |
| `execution/manager.py` | Tracks approved execution steps, dry-run checks, and rollback metadata. |
| `execution/browser_engine.py` | Native Edge/Chrome CDP automation with `WarmCDPSession` reuse, event-driven `Page.loadEventFired` wait, `proxy=None`, and prompt-injection scan. |
| `execution/windows_engine.py` | `pywinauto` UIA discovery/interaction engine with short-TTL caches and immediate action invalidation. |
| `execution/power_engine.py` | Deterministic offline Windows power control (`shutdown`, `restart`, `sleep`, `hibernate`, `sign_out`, `cancel`) with action-matched approval. |
| `execution/research_engine.py` | Live arXiv/OpenAlex paper retrieval producing grounded Markdown research reports. |
| `execution/excel_engine.py` | `openpyxl` workbook cleaning, summary statistics, chart creation, and re-open verification. |
| `perception/__init__.py`, `adaptive.py` | Zero-dependency adaptive desktop perception core: `AdaptiveFrameScheduler` (3/12/24 FPS), pure-stdlib `blake2b` `FrameDiffDetector` with dirty-ROI output, `DpiCoordinateMapper`, and honest capture backend registry. |
| `security/local_auth.py` | Per-launch 256-bit loopback `X-AURA-Token` generator with constant-time validation and Windows `icacls` owner-only ACL. |
| `security/storage_guard.py` | Disk-space preflight guard (`OK` / `WARNING` / `BLOCKED`) protecting low-space `C:` by preferring `D:\caches`. |
| `security/action_guard.py` | Two-tier inline sensitive-window/prompt-injection guard and `MouseTakeoverGuard` hardware kill switch. |
| `apps/desktop/aura_capsule.py` | Native always-on-top `tkinter` + Win32 click-through desktop capsule reading `X-AURA-Token` locally. |
| `scripts/benchmark_aura.py`, `PERFORMANCE.md` | Repeatable `p50`/`p95`/`p99` benchmark suite (local micro, FrameDiff, UIA, warm/cold CDP, live API) and measured baseline report. |
| `safety/consequence_engine.py` | Scores proposed actions by risk, reversibility, and required permission level (`P0`–`P5`). |
| `os_adapter/base.py` | Abstract cross-platform `OSAdapter` contract and `DeviceProfile` schema. |
| `os_adapter/windows.py` | Live Windows adapter for device profiling, foreground window reading, local screenshots, installed app lookup, and allowlisted app launching (`notepad`, `settings`, `device_manager`, `camera_settings`, etc.). |
| `os_adapter/stubs.py` | Honest non-fabricating placeholders for macOS and Linux (`platform_supported=False`). |
| `schemas/claims.py`, `evidence.py`, `permissions.py`, `reports.py` | Shared typed Pydantic contracts for claims, evidence provenance, `P0`–`P5` permissions, audit logs, and verification reports. |
| `taxonomy/ontology.py` | Universal 32-domain problem ontology and 17 root-cause categories with keyword classifier. |
| `observability/logging.py` | Structured JSON logging setup with secret-safe formatting. |

</details>

<details>
<summary><strong><code>services/</code> — API Server and MCP Integration</strong></summary>

| File | Importance and Purpose |
|---|---|
| `services/api/main.py` | FastAPI app factory configuring CORS, security headers, `X-Request-ID` middleware, safe exception handler, and all routers. |
| `services/api/dependencies.py` | Constructs and wires the singleton `AppContainer` (`store`, `credentials`, `plugin_manager`, `gateway`, `pipeline`, `diagnostics`, `head_agent`). |
| `services/api/routes/agent.py` | Endpoints for conversations CRUD, `/agent/message`, task approval/cancel, device profile, freeze/resume, and autonomy mode. |
| `services/api/routes/providers.py` | Endpoints for listing provider plugins, connecting/deleting DPAPI keys, toggling ON/OFF, selecting model/role, and running the 4-stage real test. |
| `services/api/routes/chat.py` | Direct chat completion endpoint routed via `ModelGateway`. |
| `services/api/routes/reliability.py` | `/verify` endpoint invoking the full AI reliability pipeline. |
| `services/api/routes/documents.py` | Upload, list, and delete `.txt`/`.md`/`.pdf` evidence documents. |
| `services/api/routes/reports.py` | Retrieve persisted verification report summaries and full reports. |
| `services/api/routes/platform.py` | Universal taxonomy, diagnostics, prompt-injection scan, MACHINA telemetry, and benchmark runner endpoints. |
| `services/api/routes/health.py` | Liveness/readiness health probe, model catalog, privacy policy, and audit log endpoints. |
| `services/mcp/server.py` | Standalone stdio JSON-RPC 2.0 MCP server exposing 8 read-only verification and diagnostic tools to external LLM hosts. |

</details>

<details>
<summary><strong><code>apps/web/</code> — Frontend Application (React + TypeScript + Vite)</strong></summary>

| File | Importance and Purpose |
|---|---|
| `index.html` | Local-only HTML entry point (zero external CDN font requests). |
| `package.json` / `package-lock.json` | Node dependencies (`react`, `framer-motion`, `lucide-react`, `tailwindcss`, `vite`, `typescript`). |
| `tsconfig.json` / `vite.config.ts` | Strict TypeScript config and Vite dev proxy pointing `/api` to `VITE_API_TARGET` (`http://127.0.0.1:8010`). |
| `src/main.tsx` | Mounts React app wrapped in `ThemeProvider`. |
| `src/index.css` | Base Tailwind imports and global resets. |
| `src/styles/themes.css` | Complete CSS variable token system driving 3 appearances x 8 design styles x 10 colour palettes (240 combos). |
| `src/theme/ThemeProvider.tsx` | Persists and applies theme, design style, palette, density, motion intensity, and custom accent preferences. |
| `src/types.ts` | Shared TypeScript interfaces for reports, diagnostics, health, and models. |
| `src/api.ts` | Strongly typed fetch client for every `/api/v1` endpoint including providers, agent tasks, and conversations. |
| `src/hooks/useVoice.ts` | Browser `SpeechRecognition` + `speechSynthesis` hook with continuous live mode and instant interim `isLocalStopPhrase` detector. |
| `src/App.tsx` | Active **One-Chat** interface: persistent history sidebar, live orb, voice controls, Turbo toggle, inline `SolutionComparison` cards, inline `ApprovalCard`, dynamic status-colored `What I checked` workflow traces, and modals. |
| `src/components/AuraOrb.tsx` | Animated visual centerpiece reflecting `idle`, `listening`, `thinking`, `responding`, and `completed` states. |
| `src/components/AmbientBackdrop.tsx` | Subtle theme-reactive background gradient/effect layer. |
| `src/components/FreezeOverlay.tsx` | Real `performance.now()` 1.0s-to-0.0s countdown freeze confirmation overlay triggered on `STOP`. |
| `src/components/ModelsKeysModal.tsx` | Compact plugin modal for API keys, official **Get API key** links, DPAPI banner, `ON`/`OFF` toggles, model/role pickers, and 4-stage live test logs. |
| `src/components/ThemeStudioView.tsx` | Interactive appearance, design style, palette, motion, and density studio. |
| `src/components/*View.tsx`, `Sidebar.tsx`, `VerdictBadge.tsx` | Earlier multi-tab workbench views (`DashboardView`, `VerifyView`, `DiagnosticsView`, `CodeAgentAuditView`, `MachinaView`, `ChatView`, `DocumentsView`, `HistoryView`, `TaxonomyView`, `BenchmarksView`, `SettingsView`) retained cleanly as reusable components. |

</details>

<details>
<summary><strong><code>tests/</code>, <code>evaluation/</code>, <code>scripts/</code>, <code>docs/</code>, <code>Documents/</code>, <code>research_references/</code>, <code>third_party/</code></strong></summary>

| Folder / File | Importance and Purpose |
|---|---|
| `tests/conftest.py` | Shared pytest fixtures isolating temporary SQLite databases and DPAPI vaults. |
| `tests/unit/*.py` | Unit tests covering claim extraction/classification, deterministic math/AST, retrieval, privacy router, platform engines, and verdict pipeline. |
| `tests/integration/test_api.py` | End-to-end FastAPI REST contract tests. |
| `tests/integration/test_head_agent.py` | Head Agent orchestration, conversation persistence, and approval tests. |
| `tests/integration/test_interrupt_turbo_solutions.py` | Zero-LLM `STOP`/freeze, Turbo parallel execution, and solution comparison tests. |
| `tests/integration/test_providers_and_routing.py` | DPAPI roundtrip, secret masking, provider API lifecycle, Wi-Fi `netsh` parser, camera follow-up routing, and P3 ISP breakdown tests. |
| `tests/integration/test_bug_fixes_gemini_and_verification.py` | Regression tests for Gemini 401/404/429/timeout/malformed errors, 4-stage test rejecting retired models, fallback provider routing, zero-LLM diagnostics, and honest Error 45 verification. |
| `tests/security/test_security.py` | Security checks for injection scanning, redaction, safe file bounds, and headers. |
| `evaluation/datasets/reliability_seed.jsonl` | 40-item handcrafted seed reliability evaluation dataset. |
| `evaluation/run_benchmark.py` | Reproducible CLI benchmark runner printing exact match and verdict breakdown. |
| `scripts/setup.ps1`, `start.ps1`, `test.ps1` | PowerShell automation helpers for setup, running stack, and running test suites. |
| `docs/api.md`, `architecture.md`, `roadmap.md`, `security.md` | Engineering reference notes for API, architecture, roadmap, and security. |
| `docs/diagrams/` | Vector-clean PNG diagrams, hero visual, and `generate_diagrams.py` source script. |
| `docs/screenshots/` | Real captured screenshots from the running AURA application. |
| `Documents/` | Academic deliverables mirroring the reference format: SRS, RMMM Risk Mitigation Plan, Architecture & Diagrams guide, CSV Research Comparison, and IEEE Conference Paper (`.md` and `.tex`). |
| `research_references/` | Annotated bibliography (`README.md`), IEEE `References.txt`, BibTeX `References.bib`, and `COMPARISON_MATRIX.md`. |
| `third_party/THIRD_PARTY_EVALUATION.md` | Honest record explaining why external GitHub repositories could not be cloned in the sandbox (`SEC_E_UNTRUSTED_ROOT`); zero external code copied. |

</details>

<p align="center"><img src="docs/diagrams/readme_divider.svg" alt="" width="100%" /></p>

## Documentation and Research Paper Suite

| Document | Path | Description |
|---|---|---|
| Software Requirements Specification (IEEE 830) | [Documents/AURA_SRS.md](Documents/AURA_SRS.md) | Complete functional, non-functional, interface, and traceability requirements. |
| Risk Mitigation Plan (RMMM) | [Documents/AURA_Risk_Mitigation_Plan.md](Documents/AURA_Risk_Mitigation_Plan.md) | 11-item risk matrix with mitigations, monitoring, and contingencies. |
| Architecture & Diagrams Walkthrough | [Documents/AURA_Architecture_and_Diagrams.md](Documents/AURA_Architecture_and_Diagrams.md) | Plain-English guide to all 10 generated visual diagrams. |
| Research Comparison Sheet (CSV/Excel) | [Documents/AURA_Research_Comparison.csv](Documents/AURA_Research_Comparison.csv) | Side-by-side matrix comparing AURA vs. 10 academic/industry systems. |
| IEEE Conference Paper (PDF — Two-Column Print) | [Documents/Paper/AURA_IEEE_Conference_Paper.pdf](Documents/Paper/AURA_IEEE_Conference_Paper.pdf) | Publication-ready two-column IEEE conference PDF with Figures 1–6 and Tables I–IV. |
| IEEE Conference Paper (Word DOCX) | [Documents/Paper/AURA_IEEE_Conference_Paper.docx](Documents/Paper/AURA_IEEE_Conference_Paper.docx) | Fully formatted editable Microsoft Word document with embedded figures and tables. |
| IEEE Conference Paper (Markdown) | [Documents/Paper/AURA_IEEE_Conference_Paper.md](Documents/Paper/AURA_IEEE_Conference_Paper.md) | Complete paper source with formal model, live Gemini and Error 45 case studies. |
| IEEE Conference Paper (LaTeX `IEEEtran`) | [Documents/Paper/AURA_IEEE_Conference_Paper.tex](Documents/Paper/AURA_IEEE_Conference_Paper.tex) | Ready-to-compile LaTeX source referencing `research_references/References.bib`. |
| Research References & Bibliography | [research_references/README.md](research_references/README.md) | Annotated guide, `References.txt`, `References.bib`, and `COMPARISON_MATRIX.md`. |

---

## Verification and Benchmark Results

All tests were executed locally on **HP Victus 15-fa0xxx** (Windows 11 Home Single Language Build 26200, Intel Core i5-12450H, 15.68 GB RAM, NVIDIA GeForce RTX 3050 4 GB VRAM, Python 3.10.11, Node.js v22.19.0).

| Verification Check | Result | Details |
|---|---|---|
| `pytest` (Unit + Integration + Security) | **109 passed, 1 warning** | Completed in 21.15 s (zero failures) |
| `ruff check aura_core services evaluation tests apps\desktop scripts\benchmark_aura.py` | **All checks passed** | Zero style or lint errors; zero silent `except: pass` blocks |
| `npx tsc --noEmit && npm run build` | **Exit 0** | JS bundle `447.22 kB` (`136.24 kB` gzipped), CSS `62.64 kB`; zero token reference in `dist/` |
| Seed Reliability Benchmark (`evaluation/run_benchmark.py`) | **40 / 40 exact match** | Handcrafted deterministic/lexical seed set (explicitly disclosed; not an external leaderboard) |
| Live Gemini Generation Probe (`gemini-3.5-flash-lite`) | **HTTP 200 (930–1,495 ms)** | Real `generateContent` test via DPAPI key; 34 chat models discovered |
| Live End-to-End API Query (`"what is DNS?"`) | **1,347.3 ms, Verified** | Answered directly by `Google Gemini (gemini-3.5-flash-lite)` |
| Live Camera Error 45 Re-Verification | **PARTIALLY_RESOLVED** | Honestly reports `HP Wide Vision HD Camera` `Problem: 45`, `Present: false` |
| Live Loopback Auth Enforcement (`data/local/.session_token`) | **401 / 200 Verified** | Direct unauth -> `401 AUTH_REQUIRED`, wrong token -> `401 AUTH_INVALID`, Vite proxy -> `200`, ACL owner-only |
| Repository Size (Authored Text Files) | **33,420 lines** | 197 text/source/test/doc files (excl. `.venv`, `node_modules`, `.git`, `dist`, `data`, `reference`, binaries) |
| Repository Size (Every File in Folder) | **3,070,334 lines** | 13,511 total files (`252.1 MB`) incl. `.venv`, `node_modules`, `.git`, `dist`, PDFs, images, and caches |

### Real Before vs. After Performance Benchmarks (`scripts/benchmark_aura.py`)

| Operation | Before | After (`p50` / `p95` / `p99`) | Improvement | Target | Status |
| --- | ---: | --- | --- | --- | --- |
| Edge CDP navigate (`data:text/html`) | `1,112.6–1,130.0 ms` (cold) | **`66.75 / 78.50 / 78.50 ms`** (warm) | ~16.8x faster | `< 150 ms` | VERIFIED PASS |
| Edge CDP `eval_current` (warm page) | N/A | **`0.81 / 5.99 / 7.00 ms`** | New capability | `< 150 ms` | VERIFIED PASS |
| Edge CDP remote (`docs.python.org/3/`) | `2,075.3 ms` (cold) | **`317.7 ms`** (warm) | ~6.5x faster | network | VERIFIED |
| Live `GET /api/v1/health` | `102.73 / 115.29 ms` | **`30.47 / 36.69 / 37.52 ms`** | ~3.4x faster | `100–250 ms` | VERIFIED PASS |
| Live `GET /api/v1/system/health` | `120.90 / 145.58 ms` | **`33.99 / 49.28 / 55.10 ms`** | ~3.6x faster | `100–250 ms` | VERIFIED PASS |
| Live `POST /api/v1/agent/freeze` (Stop) | `17.31 / 26.63 ms` | **`20.30 / 23.89 / 28.67 ms`** | Stable | `< 150 ms` | VERIFIED PASS |
| Live `POST /api/v1/agent/resume` | `16.05 / 23.00 ms` | **`3.99 / 19.09 / 22.54 ms`** | ~4.0x faster p50 | `< 150 ms` | VERIFIED PASS |
| 720p pure-stdlib `FrameDiffDetector` | N/A | **static `0.264 ms` / ROI `0.232 ms`** | New capability | real-time local | VERIFIED |
| UIA `list_open_windows` (cold -> warm) | `486.9 ms` | **cold `432.54 ms` -> `0.001 / 0.003 ms`** | Cache hit instant | avoid re-walk | VERIFIED |

> Full raw breakdown, storage constraints (`C:` `~1.9 GB` `WARNING`, `D:` `~169 GB` `OK`), and unmeasured items (voice barge-in, DXGI/WGC FPS, Skydive head-to-head) are recorded honestly in [PERFORMANCE.md](PERFORMANCE.md).

---

## Security, Privacy, and Key Storage Architecture

- **Per-Launch Loopback Session Auth:** Every backend startup generates a fresh 256-bit `X-AURA-Token` stored in `data/local/.session_token` with Windows `icacls` owner-only `(R,W)` ACL. Vite injects the header strictly server-side inside its dev proxy (zero token in browser JS, `localStorage`, or `dist/`).
- **Zero Silent Exception Swallowing:** All 17 silent `except ...: pass` blocks in runtime Python modules have been replaced with safe exception-type-only structured logging (`logger.debug` / `logger.warning`), preventing secret leakage while preserving debuggability.
- **Disk-Space Preflight Guard:** `aura_core/security/storage_guard.py` enforces `OK` / `WARNING` / `BLOCKED` thresholds and keeps caches/browser profiles on `D:\caches` away from low-space `C:`.
- **Windows DPAPI Encryption:** Stored API keys reside in `data/local/credentials.dpapi.json` encrypted via `CryptProtectData` and bound to the local Windows user account.
- **Zero Plaintext Leakage:** Raw keys are never written to SQLite (`aura.db`), browser `localStorage`, application logs, error JSON payloads, or Git commits. Gemini keys travel via the `x-goog-api-key` HTTP header rather than URL query parameters.
- **Allowlisted Host Operations:** Diagnostic collectors run fixed read-only snippets; application launching is restricted to an explicit allowlist (`ALLOWLISTED_APPS` in `windows.py`).
- **Disclosed External Calls:** Cloud LLM plugins remain `OFF` until explicitly configured and enabled. The optional `ipinfo.io/json` ISP lookup runs only when the user explicitly asks who supplies their internet.
- **Immediate Safety Freeze:** Voice or typed `"STOP"` halts execution immediately via `AuraInterruptManager` without waiting for any LLM response.

---

## API Endpoints and MCP Tools

### Key REST Endpoints (`/api/v1`)
- `GET /health` — **Public** liveness/readiness probe (Ollama TTL-cached, DB ping, honest capability flags).
- `GET /system/health` — **Protected** parallel health report (DB, auth, DPAPI vault, `C:`/`D:` disk preflight, provider status counts, capture backends).
- `GET /providers` | `POST /providers/{id}/connect` | `PATCH /providers/{id}` | `POST /providers/{id}/test` | `DELETE /providers/{id}/key` — Full DPAPI plugin lifecycle and 4-stage real test.
- `GET/POST /conversations` | `GET/PATCH/DELETE /conversations/{id}` — Persistent ChatGPT-style history.
- `POST /agent/message` | `POST /agent/tasks/{id}/approve` | `POST /agent/tasks/{id}/cancel` | `POST /agent/freeze` | `POST /agent/resume` | `POST /agent/autonomy` — Head Agent orchestration.
- `POST /verify` | `GET /reports` | `GET /reports/{id}` — AI Reliability verification pipeline.
- `GET/POST /documents` | `DELETE /documents/{id}` — Document ingestion and provenance store.
- `GET /taxonomy` | `POST /taxonomy/classify` | `POST /diagnostics/start` | `POST /security/scan-injection` | `POST /telemetry/machina` | `POST /benchmarks/run` — Universal platform engines.

### Companion MCP Server (`services/mcp/server.py`)
Stdio JSON-RPC 2.0 server exposing 8 explicit read-only verification and diagnostic tools for compatible external LLM hosts (Claude Desktop, IDE agents, MCP clients).

---

## Quick Start Guide

### Prerequisites
- Windows 10/11 (full live diagnostics), Python 3.10+, Node.js 18+, and optionally [Ollama](https://ollama.com/) for offline local chat.

### 1. Backend Setup (FastAPI on port `8010`)
```powershell
cd D:\Projects\AURA
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn services.api.main:app --host 127.0.0.1 --port 8010
```

### 2. Frontend Setup (React + Vite on port `5173`)
```powershell
cd D:\Projects\AURA\apps\web
npm install
$env:VITE_API_TARGET = "http://127.0.0.1:8010"
npm run dev -- --host 127.0.0.1 --port 5173
```

### 3. Run Tests and Lint
```powershell
cd D:\Projects\AURA
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check aura_core services evaluation tests
cd apps\web
npm run typecheck
npm run build
```

### 4. Connect an AI Model (Optional)
1. Open `http://127.0.0.1:5173`.
2. Click the **Models & Keys** icon (key icon in the bottom-left sidebar).
3. Click **Get API key** for your chosen provider (e.g., Google AI Studio for Gemini).
4. Paste your key, click **Save key**, select **`gemini-3.5-flash-lite`** (or click **Test** to discover live models), and confirm **Connected & Working**.

---

## Roadmap and Known Limitations

- **Hardware Camera Repairs:** Windows Error 45 (`CM_PROB_PHANTOM`, `Present: false`) indicates Windows cannot detect the physical USB camera device; AURA accurately reports the fault and guides safe checks (Fn kill-switch, BIOS `F10 -> Integrated Camera`, Device Manager hardware scan, or ribbon cable inspection) rather than pretending a software launch fixed it.
- **Cross-Platform Parity:** Implement and test native `MacOSAdapter` and `LinuxAdapter` on real hardware.
- **Desktop Packaging:** Wrap AURA in Tauri or Electron for native Windows system-tray minimization and global hotkeys.
- **Expanded Benchmarks:** Evaluate claim verification against public datasets (FEVER, TruthfulQA, HaluEval).
- **Voice Cloning:** Add an optional, consent-gated, encrypted neural TTS cloning engine.

---

<p align="center"><img src="docs/diagrams/readme_divider.svg" alt="" width="100%" /></p>

## License

<p align="center">
  <img src="docs/diagrams/license_card.svg" alt="MIT License Certificate for AURA" width="100%" />
</p>

This project is released under the **MIT License** (OSI-approved). The canonical plain-text license file is located at [LICENSE](LICENSE) so GitHub and automated tooling automatically detect and classify the repository.

<details>
<summary><strong>View Full MIT License Text</strong></summary>

```text
MIT License

Copyright (c) 2026 Soham Haridas Gaikwad (2024800030), Sanika Gangane (2024800031), and Rutuja Kadam (2024800051)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

</details>

<br/>

<div align="center">
  <img src="docs/diagrams/readme_footer.svg" alt="AURA Team Footer — S.P.I.T. CSE Mumbai" width="100%" />
</div>
