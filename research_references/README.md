# Research References & Annotated Bibliography

This folder collects the peer-reviewed papers, technical standards, and open-source engineering references informing **AURA v0.1** (*Autonomous Universal Reasoning & Action*).

## Contents
- `References.txt` — Numbered IEEE-style plain-text references matching the AURA conference paper.
- `References.bib` — Complete BibTeX database for LaTeX compilation.
- `COMPARISON_MATRIX.md` — Structured technical comparison of AURA against AI reliability research, desktop computer-use agents, and OS diagnostic tools.

## Key Reference Themes
1. **Atomic Claim Verification & Hallucination Mitigation:** Lewis et al. (RAG), Min et al. (FActScore), Manakul et al. (SelfCheckGPT), Zheng et al. (LLM-as-a-Judge limitations), Ji et al. (Hallucination Survey).
2. **Agentic Planning & Tool Execution:** Yao et al. (ReAct), Schick et al. (Toolformer), Anthropic Model Context Protocol (MCP) specification.
3. **Computer-Use & Desktop Automation Infrastructure:** Microsoft Hybrid Computer Use (HCU), Vercel `agent-desktop`, Freefall, ThinkFlowLab `openSkydive`, Simular Agent S. (Note: sandbox TLS blocked direct cloning of external GitHub repos; see `third_party/THIRD_PARTY_EVALUATION.md`.)
4. **Security, Privacy & Prompt Injection Defence:** OWASP Top 10 for LLM Applications, Microsoft Windows DPAPI (`CryptProtectData`), Greshake et al. (Indirect Prompt Injection).
5. **Diagnostics & Reliability Engineering:** Microsoft Windows PnP Problem Codes (Code 45 / `CM_PROB_PHANTOM`), DMTF CIM / Windows WMI, ISO/IEC 21031 (SCI estimation methodology for optional GPU energy reporting).
