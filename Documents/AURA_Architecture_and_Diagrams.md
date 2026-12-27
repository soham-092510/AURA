# AURA Architecture & Diagrams Guide

This document provides simple, plain-English explanations for every generated diagram stored in `docs/diagrams/`.

1. **Hero Architecture Illustration** (`docs/diagrams/aura_architecture_hero.jpg`): High-level conceptual visual showing the one-chat voice interface at the top, the central orchestration hub, dual verified local and cloud shields, and six bottom hardware/data diagnostic probes.
2. **System Architecture Diagram** (`docs/diagrams/system_architecture.png`): Five-plane technical architecture showing exactly how the React frontend, FastAPI gateway, `AuraHeadAgent`, AI reasoning plane, deterministic tool plane, SQLite store, and Windows DPAPI vault connect.
3. **DFD Level 0 — Context Diagram** (`docs/diagrams/dfd_level0.png`): Treats AURA as a single process (`0.0`) and illustrates every external actor and trust boundary entering or leaving the platform.
4. **DFD Level 1 — Subsystem Decomposition** (`docs/diagrams/dfd_level1.png`): Expands AURA into six core processes (`P1`–`P6`) and five data stores (`D1`–`D5`), highlighting that raw API keys enter only `D5` (Windows DPAPI Vault) and never SQLite.
5. **UML Use Case Diagram** (`docs/diagrams/uml_use_case.png`): Shows actors (`End User`, `Power User / Dev`, `LLM Provider API`, `Windows Host OS`) and 13 platform use cases with `<<include>>` and `<<extend>>` relationships.
6. **UML Class Diagram** (`docs/diagrams/uml_class.png`): Maps backend classes, fields, methods, inheritance (`LLMProvider` subclasses, `OSAdapter` subclasses), and structured `ModelProviderError`.
7. **UML Object Diagram** (`docs/diagrams/uml_object.png`): Depicts real observed runtime instances from the HP Victus 15-fa0xxx test session (including `gemini-3.5-flash-lite` at `930.4 ms`, `Error 45`, and `Intel AX211`).
8. **UML Sequence Diagram** (`docs/diagrams/uml_sequence.png`): Traces the exact message sequence from user camera complaint through approval, app launch, mandatory post-action re-enumeration, and honest `PARTIALLY_RESOLVED` response.
9. **ER Database Schema** (`docs/diagrams/er_database_schema.png`): Documents all 10 tables in `data/local/aura.db` plus the separated `credentials.dpapi.json` vault.
10. **Task Verification State Machine** (`docs/diagrams/verification_state_machine.png`): Shows every lifecycle state enforcing honest separation between `ACTION_COMPLETED`, `PARTIALLY_RESOLVED`, `RESOLVED_VERIFIED`, `CANCELLED`, and `FROZEN`.
