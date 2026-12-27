# Comparative Literature and Platform Analysis

This document contrasts **AURA v0.1** against foundational AI reliability research, modern desktop computer-use agents, and native operating-system diagnostics tools. A machine-readable spreadsheet version is available at `Documents/AURA_Research_Comparison.csv`.

## 1. AI Reliability and Verification Systems

| System | Core Mechanism | Strengths | Gaps Addressed by AURA |
|---|---|---|---|
| RAG (Lewis et al., 2020) | Dense document retrieval + conditioned generation | Grounds answers in external corpora | Retrieval does not guarantee entailment; AURA adds claim-level deterministic checks and conflict detection. |
| FActScore (Min et al., 2023) | Atomic fact decomposition vs. Wikipedia | Granular claim precision metric | Primarily offline biography evaluation; AURA runs inline across uploaded PDFs, math, code, and conversation history. |
| SelfCheckGPT (Manakul et al., 2023) | Black-box sampling consistency | Requires no external database | Multi-sample inference is slow on consumer RAM/VRAM and misses consistently repeated hallucinations. |
| LLM-as-a-Judge (Zheng et al., 2023) | Preference scoring by strong LLM | Flexible qualitative evaluation | Correlated model biases; AURA treats LLM judgment as secondary to deterministic math/AST and provenance checks. |

## 2. Desktop Computer-Use Agents

| Project | License | Strength | Key Limitation Observed |
|---|---|---|---|
| Microsoft HCU | MIT | Combines programmatic shell, accessibility tree, and visual GUI actions via MCP | Focused on UI manipulation; lacks claim verification, DPAPI LLM plugin management, and deep device/SMART diagnostics. |
| Vercel `agent-desktop` | Apache 2.0 | Clean cross-platform accessibility CLI | No built-in AI reliability engine or hardware root-cause comparison matrix. |
| Freefall | MIT | Fast voice-and-screen pipeline with streaming decisions and interruption | macOS-first; Windows support marked preview. |
| ThinkFlowLab `openSkydive` | Apache 2.0 | Visible multi-mode desktop agent with MCP integration | Windows direct input marked preview; no built-in Error 45 / Wi-Fi / SMART diagnostics. |
| Simular Agent S | Apache 2.0 | Research-oriented OSWorld desktop agent | Heavy compute footprint unsuitable as-is for constrained 4 GB VRAM laptops. |

## 3. AURA Architectural Differentiation
1. **Dual Execution Path:** Deterministic hardware/software diagnostic tools run cleanly even when every AI model plugin is disabled or unreachable.
2. **Honest Objective Verification:** Explicitly separates action execution (`ACTION_COMPLETED`) from objective problem resolution (`PARTIALLY_RESOLVED` vs. `RESOLVED_VERIFIED`).
3. **4-Stage Real Provider Validation:** Prevents false `Connected` indicators by testing credentials, model discovery, model availability, and real text generation before marking any LLM plugin usable.
4. **OS-Protected Multi-Provider Plugins:** Stores API keys strictly in Windows DPAPI (`CryptProtectData`) outside SQLite, browser storage, logs, and Git, with header-based transmission (`x-goog-api-key`).
