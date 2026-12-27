# AURA: A Dual-Path, Model-Independent Platform for AI Reliability Verification, Read-Only System Diagnostics, and Honest Human-Supervised Agency

**Soham Haridas Gaikwad** (Leader, UID: 2024800030), **Sanika Gangane** (UID: 2024800031), **Rutuja Kadam** (UID: 2024800051)  
*Department of Computer Science & Engineering, Bharatiya Vidya Bhavan's Sardar Patel Institute of Technology (S.P.I.T.),*  
*Autonomous Institute Affiliated to University of Mumbai, Mumbai, Maharashtra, India*

---

## Abstract

Large Language Models (LLMs) and agentic assistants increasingly mediate software engineering, knowledge synthesis, and end-user troubleshooting. Yet existing deployments suffer from three recurring reliability failures: (1) unsupported factual, mathematical, and citation hallucinations presented with undue confidence; (2) tight coupling between user-facing tools and a single cloud LLM, causing diagnostic workflows to fail completely when a model API returns an error or a model ID is retired; and (3) false completion reporting, wherein an agent launches an application (e.g., Windows Device Manager) and declares a hardware problem "resolved and verified" without re-checking the actual device state. This paper presents **AURA** (*Autonomous Universal Reasoning & Action*), a local-first, model-independent engineering platform that addresses all three failures through a strict dual-path architecture. The AI reasoning path unifies six interchangeable provider plugins (Ollama, OpenAI, Anthropic Claude, Google Gemini, OpenRouter, and custom OpenAI-compatible endpoints) secured via Windows Data Protection API (DPAPI) encryption, header-based credential transmission, structured HTTP error classification, bounded retries, and a four-stage live generation check that prohibits false `Connected` indicators. Independently, the deterministic tool path executes claim extraction, arithmetic and Python AST checks, document provenance retrieval, read-only Windows hardware diagnostics (camera PnP, Wi-Fi chipset, explicitly disclosed external ISP/ASN lookup, Bluetooth, disk SMART counters, battery capacity, and GPU thermals), and allowlisted human-approved actions with mandatory post-action objective re-verification. Verified results on an HP Victus 15-fa0xxx Windows 11 host demonstrate 64/64 passing automated unit, integration, and security tests, zero lint/type/build errors, live Gemini generation latency of 930–1,495 ms on `gemini-3.5-flash-lite` (after detecting and diagnosing a real HTTP 404 retirement error on `gemini-2.0-flash`), and honest `PARTIALLY_RESOLVED` classification when opening Device Manager fails to clear Windows Error 45 (`CM_PROB_PHANTOM`).

**Index Terms—** AI Reliability, Claim Verification, Agentic Systems, Model Context Protocol (MCP), Local-First Privacy, Windows DPAPI, System Diagnostics, Objective Verification, Error 45, Hybrid Model Gateway.

---

## I. Introduction

General-purpose LLMs [1], [6], [7] have rapidly expanded from conversational interfaces into software debugging, document analysis, and desktop troubleshooting. Despite rapid capability gains, empirical surveys document persistent failure modes including fabricated citations, arithmetic errors, context contradictions, indirect prompt injection [8], [9], and overconfident reasoning [4].

Simultaneously, an emerging class of computer-use agents—including Microsoft Hybrid Computer Use (HCU) [11], Vercel `agent-desktop` [12], ThinkFlowLab `openSkydive` [13], Freefall [14], and Simular Agent S [15]—connects vision/language models directly to operating-system controls. While impressive at UI manipulation, existing assistants exhibit three practical reliability gaps when deployed on ordinary consumer laptops:

1. **Fragile Model Coupling:** Treating API key persistence as proof of connectivity allows retired or misconfigured models (e.g., `gemini-2.0-flash` returning HTTP `404 NOT_FOUND`) to silently break the entire assistant, disabling even local read-only diagnostics that require no LLM.
2. **Opaque Failure Collapse:** Swallowing provider HTTP codes and error bodies into generic exceptions prevents users and developers from distinguishing invalid credentials (`401`/`403`) from retired models (`404`), transient rate limits (`429`), quota exhaustion, or network timeouts.
3. **Action–Objective Conflation:** Reporting "Done and verified!" immediately after spawning a diagnostic GUI (`devmgmt.msc`) conflates *action execution* with *objective problem resolution*, misleading users about unresolved hardware faults such as Windows Error 45 (`CM_PROB_PHANTOM`) [16].

To address these gaps, this paper introduces **AURA v0.1**, making four concrete engineering contributions:
- **Dual-Path Head Agent Orchestration:** Cleanly separates the optional LLM reasoning path from an independent deterministic diagnostic and verification path, ensuring core hardware/software tools remain operational even with zero AI models enabled.
- **Four-Stage Provider Validation and DPAPI Security:** Encrypts user API keys outside SQLite using Windows DPAPI (`CryptProtectData`) [17], transmits Gemini keys via the `x-goog-api-key` header, classifies failures into structured redacted schemas, and marks a provider `connected_working` only after a real generation call returns readable output.
- **Honest Objective Verification State Machine:** Explicitly separates `ACTION_COMPLETED`, `PARTIALLY_RESOLVED`, and `RESOLVED_VERIFIED`, automatically re-enumerating PnP hardware after camera-repair approvals.
- **Unified One-Chat + Companion MCP Architecture:** Combines a multi-theme React/TypeScript single-chat interface (240 style/appearance/palette combinations, two-way voice, zero-LLM instant `STOP` / 1.0-second freeze) with an 8-tool MCP stdio JSON-RPC 2.0 server [10].

---

## II. Related Work & Comparative Analysis

Existing literature spans three distinct silos:

**A. Hallucination Detection and Fact Verification.** Retrieval-Augmented Generation (RAG) [1] grounds outputs in retrieved passages but does not guarantee faithful synthesis. FActScore [2] decomposes long-form text into atomic claims verified against Wikipedia, inspiring AURA's atomic claim extraction pipeline. SelfCheckGPT [3] detects inconsistency via multi-sample generation, though repeated sampling is prohibitively slow on memory-constrained consumer laptops (e.g., <1 GB free RAM). Zheng et al. [5] document position and verbosity biases in LLM-as-a-judge evaluation, motivating AURA's preference for deterministic computation (Python arithmetic/AST) and exact passage provenance prior to any model-based check.

**B. Desktop Computer-Use Agents.** Microsoft HCU [11] exposes programmatic, accessibility-tree, and visual GUI primitives via MCP [10]. Vercel `agent-desktop` [12] targets cross-platform native accessibility trees. Freefall [14] pioneers low-latency voice-and-screen incremental action streaming with interruption gates, while `openSkydive` [13] provides visible multi-mode workflows. Simular Agent S [15] benchmarks OSWorld desktop tasks. Unlike AURA, none integrate atomic claim verification, a DPAPI-protected multi-vendor LLM plugin manager with real generation testing, and deep read-only Windows PnP/SMART/Wi-Fi/ISP diagnostics under one single-chat orchestrator.

**C. Table I — Comparative Matrix**

| System / Reference | Primary Focus | Local-First / Privacy | Deterministic Verification | OS Hardware Diagnostics | Objective Post-Action Verify | MCP Support |
|---|---|---|---|---|---|---|
| RAG [1] | Grounded generation | Configurable | No | No | N/A | No |
| FActScore [2] | Atomic factual precision | Partial | No (retriever/LLM) | No | N/A | No |
| SelfCheckGPT [3] | Sampling consistency | Yes (local LLM) | No (stochastic) | No | N/A | No |
| Microsoft HCU [11] | Desktop GUI MCP | Yes | Partial (shell) | Generic UI | No | Yes |
| Vercel `agent-desktop` [12] | Accessibility CLI | Yes | Control state | No | Partial | Yes |
| Freefall [14] | Voice/screen agent | Partial | Safety gate | No | Partial | No |
| `openSkydive` [13] | Desktop agent | Configurable | No | No | Partial | Yes |
| **AURA v0.1 (Ours)** | **Unified reliability + diag + agent** | **Yes (DPAPI vault)** | **Yes (math, AST, provenance)** | **Yes (Camera, Wi-Fi, P3 ISP, BT, SMART)** | **Yes (re-checks Error 45)** | **Yes (8 tools)** |

---

## III. System Architecture

![AURA Five-Plane System Architecture](../../docs/diagrams/system_architecture.png)

AURA comprises five strictly separated planes:
1. **Presentation & Integration Plane:** Single-chat React + TypeScript interface with persistent ChatGPT-style history sidebar, `Models & Keys` plugin modal, `Theme Studio` (3 appearances × 8 design styles × 10 colour palettes), `My Laptop` profile modal, Web Speech voice hook with continuous live mode and instant stop-phrase interception, plus the standalone MCP stdio server (`services/mcp/server.py`).
2. **API Routing & Security Gateway:** FastAPI ASGI application exposing versioned `/api/v1` endpoints (`agent.py`, `providers.py`, `reliability.py`, `documents.py`, `reports.py`, `platform.py`, `health.py`), CORS controls, `X-Request-ID` tracing, safe unhandled exception handlers, and prompt-injection scanning.
3. **Head Agent Orchestrator:** `AuraHeadAgent` routes requests using recent conversation context (`_recent_topic()`), coordinates the zero-LLM priority `AuraInterruptManager`, ranks multi-option repair paths via `SolutionComparison`, and preserves deterministic tool independence.
4. **Core Engines (Dual Path):** Plane 4A handles the optional LLM reasoning path (`ProviderPluginManager`, `ModelGateway`, `ModelRouter`) and `ReliabilityPipeline`; Plane 4B executes deterministic Windows read-only collectors (`camera.py`, `wifi.py`, `bluetooth.py`, `system_health.py`, `network.py`), `OSAdapter`, `DiagnosticEngine`, and scoped file safety (`safe_files.py`).
5. **Persistence & Credential Isolation:** Ten SQLite tables in `data/local/aura.db` store all application state, while raw API keys reside exclusively inside `data/local/credentials.dpapi.json` protected by Windows DPAPI (`CryptProtectData`).

---

## IV. Formal Verification & Provider Reliability Model

### A. Claim Verification Status Partition
Given an AI-generated answer $A$ and optional evidence set $E$ (uploaded documents, conversation history, deterministic evaluators), AURA decomposes $A$ into atomic claims $C = \{c_1, c_2, \dots, c_n\}$. Each claim $c_i$ is assigned a deterministic or evidence-backed verdict $v(c_i) \in \{\text{SUPPORTED}, \text{CONTRADICTED}, \text{INSUFFICIENT\_EVIDENCE}, \text{CONTEXT\_CONFLICT}, \text{UNVERIFIABLE}, \text{NOT\_APPLICABLE}\}$. Crucially, absence of contradiction never maps to `SUPPORTED`:

$$v(c_i) = \text{INSUFFICIENT\_EVIDENCE} \iff \text{support}(c_i, E) = \emptyset \land \text{contradict}(c_i, E) = \emptyset$$

### B. Objective Verification Invariant
For any approved action sequence $S = [a_1, \dots, a_k]$ executing under objective type $\tau$, let $\text{exec}(S) \in \{0, 1\}$ denote whether all allowlisted tool calls returned successfully, and let $\text{verify}(\tau) \in \{0, 1\}$ denote an independent post-action check of the target condition (e.g., `Present = true ∧ Problem ≠ 45` for `camera_repair`). AURA enforces:

$$\text{status}(T) = \begin{cases} \text{FAILED} & \text{if } \text{exec}(S) = 0 \\ \text{PARTIALLY\_RESOLVED} & \text{if } \text{exec}(S) = 1 \land \text{verify}(\tau) = 0 \\ \text{RESOLVED\_VERIFIED} & \text{if } \text{exec}(S) = 1 \land \text{verify}(\tau) = 1 \end{cases}$$

This invariant prevents the common agent defect of declaring hardware repair success immediately after launching a settings or management GUI.

### C. Optional GPU Energy Estimation
Consistent with ISO/IEC 21031 (SCI) [19] principles, `system_health.py` reports measured NVIDIA GPU power draw $P_{\text{GPU}}$ (via `nvidia-smi`) strictly labeled as an **ESTIMATE** for GPU draw alone (excluding CPU, display, and motherboard power):

$$E_{\text{GPU}} = \frac{P_{\text{GPU}}}{1000} \cdot t \;\;[\text{kWh}], \qquad C_{\text{GPU}} = E_{\text{GPU}} \cdot I_{\text{grid}} \;\;[\text{kg CO}_2]$$

---

## V. Live Experimental Results & Case Study

All evaluations were executed on the physical target laptop: **HP Victus 15-fa0xxx** (BIOS `F.28`), Windows 11 Home Single Language (Build `26200`), Intel Core i5-12450H (8C/12T), 15.68 GB RAM (~0.5–0.7 GB free during heavy multitasking), NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB VRAM), Python 3.10.11, Node.js v22.19.0.

### A. Real-World Gemini Provider Debugging Study
During live testing with a user-entered Gemini API key stored via Windows DPAPI, `GET /models` returned HTTP `200` (50 `generateContent` entries), yet chat calls repeatedly failed. Probing the actual generation endpoint revealed the exact redacted error:
- `gemini-2.0-flash`: **HTTP `404 NOT_FOUND`** (model retired; Google recommended upgrading)
- `gemini-2.5-flash` & `gemini-2.5-flash-lite`: **HTTP `404 NOT_FOUND`** (deprecated for new keys)
- `gemini-3.1-flash-lite`: **HTTP `200` in 991 ms** (replied `'OK'`)
- `gemini-3.5-flash-lite`: **HTTP `200` in 930–1,495 ms** (replied `'OK'`; **34 chat-capable models discovered**)
- `gemini-3.5-flash`: **HTTP `200` in 8,813 ms** (replied `'OK'`)
- `gemini-3.8-flash`: `ReadTimeout` (>20 s)

Switching the default model to `gemini-3.5-flash-lite`, moving the key to the `x-goog-api-key` header, and requiring a real generation request in `test_provider()` resolved the failure end-to-end. A live REST query (`"In one short sentence, what is DNS?"`) completed in **1,347.3 ms** (`VERIFIED: True`, answered directly by `gemini-3.5-flash-lite`).

### B. HP Victus Camera Error 45 Honest Verification Case Study
On the live HP Victus host, `collect_camera_diagnostics()` measured:
- Device: `HP Wide Vision HD Camera` (`USB\VID_0408&PID_5482&MI_00\6&8323D14&0&0000`)
- PnP Status: `Unknown`, Problem Code: **`45` (`CM_PROB_PHANTOM`)**, `Present: false`
- Windows Services: `camsvc`, `FrameServer`, `FrameServerMonitor` all `Running` (`Automatic`)
- Privacy Consent (`HKLM`/`HKCU`/`NonPackaged`): all `Allow`

Following our fix, approving the **Open Device Manager & Camera Settings safely** card launches both tools and immediately re-runs PnP enumeration, returning `status = PARTIALLY_RESOLVED` and `verified = False`: *"Apps opened — but your camera is NOT fixed yet."* Asking *"have you solved my camera?"* triggers a fresh live check even when all LLMs are turned `OFF`.

### C. Automated Verification & Seed Benchmark Summary

| Check | Scope | Result |
|---|---|---|
| `pytest` | Full unit, integration, security, Gemini error/fallback, Error 45 suites | **64 passed, 1 warning** (17.20 s) |
| `ruff check` | `aura_core`, `services`, `evaluation`, `tests` | **All checks passed** |
| `tsc --noEmit` & `vite build` | Frontend React/TypeScript production bundle | **Exit 0** (JS 434.59 kB / 133.60 kB gzip) |
| Seed reliability benchmark | 40-item handcrafted deterministic/lexical seed (`reliability_seed.jsonl`) | **40/40 exact match** *(disclosed: small handcrafted seed, not an external leaderboard)* |
| Live Browser QA | Zero console errors, zero HTTP >= 400 across 42 requests | **Passed** |

---

## VI. Limitations & Future Work

1. **Cross-Platform Coverage:** Only `WindowsAdapter` is live and tested; macOS and Linux adapters are honest stubs awaiting hardware verification.
2. **External Open-Source Evaluation:** Outbound `git` TLS in the development sandbox returned `SEC_E_UNTRUSTED_ROOT`, blocking direct cloning of `Freefall`, `openSkydive`, HCU, and `agent-desktop`.
3. **Evaluation Scale:** The 40-item seed benchmark validates pipeline correctness rather than open-domain LLM hallucination recall. Expanding to FEVER/TruthfulQA/HaluEval subsets is planned for v0.2.
4. **Desktop Shell & Voice Cloning:** Native Windows system-tray minimization requires Tauri/Electron packaging. Personal voice cloning requires a dedicated encrypted local/consent-gated neural TTS engine rather than browser `speechSynthesis`.

---

## VII. Conclusion

AURA v0.1 demonstrates that practical reliability in agentic assistants comes from disciplined systems engineering rather than larger prompts alone: keeping deterministic tools independent of fragile LLM APIs, isolating credentials via OS-backed DPAPI encryption and header transmission, refusing to mark a model `Connected` without a real generation response, and strictly separating action execution from verified objective resolution.

---

## References

See `research_references/References.txt` and `research_references/References.bib` for full IEEE-formatted citations [1]–[20].
