"""Build publication-grade IEEE Conference Paper outputs for AURA v0.1.

Generates:
  1. Documents/Paper/AURA_IEEE_Conference_Paper.pdf  (Two-column IEEE print layout via headless Edge)
  2. Documents/Paper/AURA_IEEE_Conference_Paper.docx (Formatted Word document via python-docx)

All metrics, citations, and live case-study observations are strictly factual
and reproducible from the verified HP Victus 15-fa0xxx test runs.
"""

from __future__ import annotations

import html
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAPER_DIR = Path(__file__).resolve().parent
DIAG_DIR = ROOT / "docs" / "diagrams"
SHOT_DIR = ROOT / "docs" / "screenshots"
REFS_TXT = ROOT / "research_references" / "References.txt"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
PROFILE_DIR = Path(r"D:\caches\tmp\edge_paper_pdf")

TITLE = (
    "AURA: A Dual-Path, Model-Independent Platform for AI Reliability Verification, "
    "Read-Only System Diagnostics, and Honest Human-Supervised Agency"
)

AUTHORS = [
    ("Soham Haridas Gaikwad", "Team Leader (UID: 2024800030)", "CSE, S.P.I.T., Mumbai, India"),
    ("Sanika Gangane", "UID: 2024800031", "CSE, S.P.I.T., Mumbai, India"),
    ("Rutuja Kadam", "UID: 2024800051", "CSE, S.P.I.T., Mumbai, India"),
]

AFFILIATION = (
    "Department of Computer Science & Engineering, Bharatiya Vidya Bhavan's "
    "Sardar Patel Institute of Technology (S.P.I.T.), "
    "Autonomous Institute Affiliated to University of Mumbai, Mumbai, Maharashtra, India"
)

ABSTRACT = (
    "Large Language Models (LLMs) and agentic assistants increasingly mediate software engineering, "
    "knowledge synthesis, and end-user troubleshooting. Yet existing deployments suffer from three "
    "recurring reliability failures: (1) unsupported factual, mathematical, and citation hallucinations "
    "presented with undue confidence; (2) tight coupling between user-facing tools and a single cloud LLM, "
    "causing diagnostic workflows to fail completely when a model API returns an error or a model ID is retired; "
    "and (3) false completion reporting, wherein an agent launches an application such as Windows Device Manager "
    "and declares a hardware problem resolved without re-checking actual device state. This paper presents "
    "AURA (Autonomous Universal Reasoning & Action), a local-first, model-independent engineering platform "
    "that addresses all three failures through a strict dual-path architecture. The AI reasoning path unifies "
    "six interchangeable provider plugins (Ollama, OpenAI, Anthropic Claude, Google Gemini, OpenRouter, and "
    "custom OpenAI-compatible endpoints) secured via Windows Data Protection API (DPAPI) encryption, "
    "header-based credential transmission (x-goog-api-key), structured HTTP error classification, bounded "
    "retries, and a four-stage live generation check that prohibits false 'Connected' indicators. Independently, "
    "the deterministic tool path executes claim extraction, arithmetic and Python AST checks, document "
    "provenance retrieval, read-only Windows hardware diagnostics (camera PnP, Wi-Fi chipset, explicitly "
    "disclosed external ISP/ASN lookup, Bluetooth, disk SMART counters, battery capacity, and GPU thermals), "
    "and allowlisted human-approved actions with mandatory post-action objective re-verification. Verified "
    "results on an HP Victus 15-fa0xxx Windows 11 host demonstrate 64/64 passing automated unit, integration, "
    "and security tests, zero lint/type/build errors, live Gemini generation latency of 930-1,495 ms on "
    "gemini-3.5-flash-lite (after diagnosing a real HTTP 404 retirement error on gemini-2.0-flash), and "
    "honest PARTIALLY_RESOLVED classification when opening Device Manager fails to clear Windows Error 45 "
    "(CM_PROB_PHANTOM)."
)

KEYWORDS = (
    "AI Reliability, Claim Verification, Agentic Systems, Model Context Protocol (MCP), "
    "Local-First Privacy, Windows DPAPI, System Diagnostics, Objective Verification, "
    "Error 45, Hybrid Model Gateway."
)

TABLE_COMPARISON = [
    ("RAG [1]", "Grounded generation", "Configurable", "No", "No", "N/A", "No"),
    ("FActScore [2]", "Atomic fact precision", "Partial", "No (retriever/LLM)", "No", "N/A", "No"),
    ("SelfCheckGPT [3]", "Sampling consistency", "Yes (local LLM)", "No (stochastic)", "No", "N/A", "No"),
    ("LLM-as-a-Judge [5]", "Pairwise evaluation", "Partial", "No (model bias)", "No", "N/A", "No"),
    ("Microsoft HCU [11]", "Desktop GUI MCP", "Yes (local)", "Partial (shell)", "Generic UI", "No", "Yes"),
    ("Vercel agent-desktop [12]", "Accessibility CLI", "Yes (local)", "Control state", "No", "Partial", "Yes"),
    ("Freefall [14]", "Voice/screen agent", "Partial", "Safety gate", "No", "Partial", "No"),
    ("openSkydive [13]", "Desktop agent", "Configurable", "No", "No", "Partial", "Yes"),
    ("Simular Agent S [15]", "OSWorld research", "Configurable", "No", "No", "Partial", "No"),
    ("AURA v0.1 (Ours)", "Reliability + Diag + Agent", "Yes (DPAPI)", "Yes (math/AST)", "Yes (Cam/Wi-Fi/BT/SMART)", "Yes (re-check)", "Yes (8 tools)"),
]

TABLE_GEMINI = [
    ("gemini-2.0-flash", "HTTP 404 NOT_FOUND", "Model retired; Google advised upgrade", "Failed"),
    ("gemini-2.5-flash", "HTTP 404 NOT_FOUND", "Deprecated for new API keys", "Failed"),
    ("gemini-2.5-flash-lite", "HTTP 404 NOT_FOUND", "Deprecated for new API keys", "Failed"),
    ("gemini-3.1-flash-lite", "HTTP 200 OK ('OK')", "Fastest verified generation model", "991 ms"),
    ("gemini-3.5-flash-lite", "HTTP 200 OK ('OK')", "Selected default; 34 chat models listed", "930-1,495 ms"),
    ("gemini-3.5-flash", "HTTP 200 OK ('OK')", "Full Flash tier verified", "8,813 ms"),
    ("gemini-3.8-flash", "ReadTimeout (>20 s)", "Exceeded interactive timeout budget", "Timeout"),
]

TABLE_RESULTS = [
    ("Automated pytest suite", "Unit, integration, security, Gemini 401/404/429, Error 45", "64 passed, 1 warning (17.20 s)"),
    ("Python linting (ruff)", "aura_core, services, evaluation, tests", "All checks passed (0 errors)"),
    ("Frontend typecheck & build", "tsc --noEmit and vite build", "Exit 0 (434.59 kB JS / 133.60 kB gz)"),
    ("Seed reliability benchmark", "40-item handcrafted seed (disclosed non-leaderboard set)", "40 / 40 exact match"),
    ("Live Gemini end-to-end query", "POST /api/v1/agent/message ('what is DNS?')", "1,347.3 ms, Verified (gemini-3.5-flash-lite)"),
    ("Live camera follow-up check", "HP Wide Vision HD Camera (Problem 45, Present: false)", "PARTIALLY_RESOLVED (verified=False)"),
    ("Live browser QA", "http://127.0.0.1:5173 (42 HTTP requests)", "0 console errors, 0 HTTP >= 400"),
    ("Codebase footprint", "Excluding .venv, node_modules, dist, data/", "16,971+ LOC across 129+ files"),
]

TABLE_RISKS = [
    ("R-01", "LLM hallucinations / math errors", "High / High", "Atomic extraction, deterministic math/AST, 6-state verdicts"),
    ("R-02", "API key exposure in DB/logs/URL", "Medium / Critical", "Windows DPAPI vault, x-goog-api-key header, redaction"),
    ("R-03", "Retired cloud model (HTTP 404)", "High / High", "4-stage real generation test, model discovery, fallback"),
    ("R-04", "False 'Done' after app launch", "High / High", "ACTION_COMPLETED vs PARTIALLY_RESOLVED + Error 45 re-check"),
    ("R-05", "Unauthorized OS/file changes", "Medium / Critical", "Allowlisted apps, ApprovalCard gate, zero-LLM STOP freeze"),
    ("R-06", "Prompt injection in uploads", "Medium / High", "Heuristic scanner, untrusted-data framing"),
    ("R-07", "Physical hardware fault (Code 45)", "High / Medium", "Honest limit, no blind driver reinstall, BIOS/cable guidance"),
]


def load_references() -> list[str]:
    raw = REFS_TXT.read_text(encoding="utf-8").strip()
    return [blk.strip().replace("\n", " ") for blk in raw.split("\n\n") if blk.strip()]


def build_pdf_html() -> str:
    refs = load_references()
    comp_rows = "\n".join(
        ('<tr class="ours">' if "Ours" in r[0] else "<tr>")
        + "".join(f"<td>{html.escape(c)}</td>" for c in r)
        + "</tr>"
        for r in TABLE_COMPARISON
    )
    gem_rows = "\n".join(
        "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>"
        for r in TABLE_GEMINI
    )
    res_rows = "\n".join(
        "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>"
        for r in TABLE_RESULTS
    )
    risk_rows = "\n".join(
        "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>"
        for r in TABLE_RISKS
    )
    ref_items = "\n".join(f"<p class='ref'>{html.escape(r)}</p>" for r in refs)
    author_cells = "\n".join(
        f"<div class='author'><strong>{html.escape(n)}</strong><br/><span>{html.escape(u)}</span><br/><span>{html.escape(a)}</span></div>"
        for n, u, a in AUTHORS
    )

    arch_uri = (DIAG_DIR / "system_architecture.png").as_uri()
    dfd1_uri = (DIAG_DIR / "dfd_level1.png").as_uri()
    seq_uri = (DIAG_DIR / "uml_sequence.png").as_uri()
    sm_uri = (DIAG_DIR / "verification_state_machine.png").as_uri()
    shot_home_uri = (SHOT_DIR / "01_home_one_chat.png").as_uri()
    shot_cam_uri = (SHOT_DIR / "03_camera_approval_card.png").as_uri()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{html.escape(TITLE)}</title>
<style>
  @page {{
    size: letter;
    margin: 0.56in 0.50in 0.60in 0.50in;
    @bottom-center {{
      content: "Page " counter(page);
      font-family: "Times New Roman", Georgia, serif;
      font-size: 8.5pt;
      color: #475569;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Times New Roman", Georgia, Cambria, serif;
    font-size: 9.2pt;
    line-height: 1.32;
    color: #0f172a;
    margin: 0;
    padding: 0;
  }}
  .title-block {{
    text-align: center;
    border-bottom: 1.2pt solid #0f172a;
    padding-bottom: 10pt;
    margin-bottom: 10pt;
  }}
  h1.paper-title {{
    font-size: 16.5pt;
    font-weight: 700;
    line-height: 1.2;
    margin: 0 0 8pt 0;
    letter-spacing: -0.01em;
  }}
  .authors {{
    display: flex;
    justify-content: space-around;
    gap: 12pt;
    margin: 6pt 0 5pt 0;
    font-size: 9pt;
  }}
  .author span {{ font-size: 8pt; color: #334155; font-style: italic; }}
  .affiliation {{
    font-size: 7.9pt;
    font-style: italic;
    color: #334155;
    margin: 3pt 0 0 0;
  }}
  .two-col {{
    column-count: 2;
    column-gap: 16pt;
    text-align: justify;
    hyphens: auto;
  }}
  .span-all {{
    column-span: all;
    margin: 9pt 0;
  }}
  p {{ margin: 0 0 5.5pt 0; text-indent: 10pt; }}
  p.abstract, p.keywords, p.no-indent, p.ref {{ text-indent: 0; }}
  p.abstract {{ font-size: 8.6pt; line-height: 1.28; margin-bottom: 5pt; }}
  p.keywords {{ font-size: 8.4pt; margin-bottom: 8pt; }}
  h2 {{
    font-size: 9.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    text-align: center;
    margin: 9pt 0 4pt 0;
    border-bottom: 0.5pt solid #94a3b8;
    padding-bottom: 2pt;
    break-after: avoid;
  }}
  h3 {{
    font-size: 9pt;
    font-weight: 700;
    font-style: italic;
    margin: 6pt 0 2.5pt 0;
    break-after: avoid;
  }}
  ul {{ margin: 3pt 0 5pt 14pt; padding: 0; }}
  li {{ margin-bottom: 2.5pt; font-size: 8.9pt; }}
  .eq {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #f8fafc;
    border-left: 2pt solid #334155;
    padding: 5pt 7pt;
    margin: 5pt 0;
    font-family: Cambria, "Times New Roman", serif;
    font-size: 8.7pt;
    font-style: italic;
    break-inside: avoid;
  }}
  .eq-num {{ font-style: normal; font-size: 8.3pt; color: #334155; padding-left: 6pt; }}
  figure {{
    margin: 6pt 0 8pt 0;
    padding: 4pt;
    border: 0.6pt solid #cbd5e1;
    background: #ffffff;
    break-inside: avoid;
  }}
  figure img {{ width: 100%; height: auto; display: block; }}
  figcaption {{
    font-size: 7.7pt;
    line-height: 1.24;
    color: #334155;
    margin-top: 3pt;
    text-align: left;
  }}
  .fig-pair {{
    display: flex;
    gap: 8pt;
  }}
  .fig-pair > figure {{ flex: 1; margin: 0; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 7.2pt;
    line-height: 1.2;
    margin: 4pt 0 7pt 0;
    break-inside: avoid;
  }}
  caption {{
    caption-side: top;
    font-size: 7.8pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    margin-bottom: 3pt;
    text-align: center;
  }}
  th, td {{
    border-top: 0.5pt solid #cbd5e1;
    border-bottom: 0.5pt solid #cbd5e1;
    padding: 2.8pt 3.5pt;
    text-align: left;
    vertical-align: top;
  }}
  thead th {{
    border-top: 1.1pt solid #0f172a;
    border-bottom: 0.9pt solid #0f172a;
    background: #f1f5f9;
    font-weight: 700;
  }}
  tbody tr:last-child td {{ border-bottom: 1.1pt solid #0f172a; }}
  tr.ours td {{ background: #eef2ff; font-weight: 700; }}
  p.ref {{ font-size: 7.5pt; line-height: 1.24; margin-bottom: 3pt; padding-left: 14pt; text-indent: -14pt; }}
  .code {{ font-family: Consolas, monospace; font-size: 8pt; background: #f1f5f9; padding: 0 2pt; }}
  .ack {{ font-size: 8.6pt; margin-top: 6pt; }}
</style>
</head>
<body>

<div class="title-block">
  <h1 class="paper-title">{html.escape(TITLE)}</h1>
  <div class="authors">{author_cells}</div>
  <p class="affiliation">{html.escape(AFFILIATION)}</p>
</div>

<div class="two-col">

  <p class="abstract"><strong><em>Abstract</em>—</strong>{html.escape(ABSTRACT)}</p>
  <p class="keywords"><strong><em>Index Terms</em>—</strong><em>{html.escape(KEYWORDS)}</em></p>

  <h2>I. Introduction</h2>
  <p>General-purpose Large Language Models (LLMs) [1], [6], [7] have rapidly expanded from conversational interfaces into software debugging, document analysis, and desktop troubleshooting. Despite rapid capability gains, empirical surveys document persistent failure modes including fabricated citations, arithmetic errors, context contradictions, indirect prompt injection [8], [9], and overconfident reasoning [4].</p>
  <p>Simultaneously, an emerging class of computer-use agents—including Microsoft Hybrid Computer Use (HCU) [11], Vercel <span class="code">agent-desktop</span> [12], ThinkFlowLab <span class="code">openSkydive</span> [13], Freefall [14], and Simular Agent S [15]—connects language and vision models directly to operating-system controls. While capable at GUI automation, existing assistants exhibit three recurring reliability gaps when deployed on ordinary consumer laptops:</p>
  <ul>
    <li><strong>Fragile Model Coupling:</strong> Treating API key persistence as proof of connectivity allows retired or misconfigured models (e.g., <span class="code">gemini-2.0-flash</span> returning HTTP 404 NOT_FOUND) to break the entire assistant, disabling even local read-only diagnostics that require no LLM.</li>
    <li><strong>Opaque Failure Collapse:</strong> Swallowing provider HTTP codes and error bodies into generic exceptions prevents users from distinguishing invalid credentials (401/403) from retired models (404), transient rate limits (429), quota exhaustion, or network timeouts.</li>
    <li><strong>Action-Objective Conflation:</strong> Reporting "Done and verified!" immediately after spawning a diagnostic GUI (<span class="code">devmgmt.msc</span>) conflates <em>action execution</em> with <em>objective problem resolution</em>, misleading users about unresolved hardware faults such as Windows Error 45 (<span class="code">CM_PROB_PHANTOM</span>) [16].</li>
  </ul>
  <p>To address these gaps, this paper introduces <strong>AURA v0.1</strong>, contributing: (1) dual-path Head Agent orchestration decoupling optional LLM reasoning from deterministic diagnostics; (2) four-stage live provider testing backed by Windows DPAPI credential isolation [17] and header-based authentication; (3) an honest objective-verification state machine separating <span class="code">ACTION_COMPLETED</span>, <span class="code">PARTIALLY_RESOLVED</span>, and <span class="code">RESOLVED_VERIFIED</span>; and (4) a unified one-chat web application paired with an 8-tool MCP stdio JSON-RPC 2.0 server [10].</p>

  <h2>II. Related Work &amp; Comparative Analysis</h2>
  <h3>A. Hallucination Detection and Claim Verification</h3>
  <p>Retrieval-Augmented Generation (RAG) [1] grounds outputs in retrieved passages but does not guarantee faithful synthesis. FActScore [2] decomposes long-form text into atomic claims verified against Wikipedia, directly inspiring AURA's atomic claim extraction pipeline. SelfCheckGPT [3] detects inconsistency via multi-sample agreement, though repeated sampling is prohibitively slow on memory-constrained consumer laptops (under 1 GB free RAM). Zheng et al. [5] document position and verbosity biases in LLM-as-a-judge evaluation, motivating AURA's strict preference for deterministic evaluators (arithmetic and Python AST) and exact passage provenance prior to any model-based verification.</p>
  <h3>B. Desktop Computer-Use Agents</h3>
  <p>Microsoft HCU [11] exposes programmatic, accessibility-tree, and visual GUI primitives via MCP [10]. Vercel <span class="code">agent-desktop</span> [12] targets cross-platform native accessibility trees. Freefall [14] pioneers low-latency voice-and-screen incremental action streaming with interruption gates, while <span class="code">openSkydive</span> [13] provides visible multi-mode workflows. Simular Agent S [15] benchmarks OSWorld tasks. Unlike AURA, none combine atomic claim verification, a DPAPI-protected multi-vendor LLM plugin manager with real generation testing, and deep read-only Windows PnP/SMART/Wi-Fi/ISP diagnostics under one single-chat orchestrator.</p>

  <div class="span-all">
    <table>
      <caption>TABLE I. Comparative Analysis of AURA v0.1 Against Existing Reliability Research and Desktop Agents</caption>
      <thead>
        <tr>
          <th>Reference / System</th>
          <th>Primary Focus</th>
          <th>Local-First</th>
          <th>Deterministic Verify</th>
          <th>OS Hardware Diag</th>
          <th>Objective Re-Verify</th>
          <th>MCP</th>
        </tr>
      </thead>
      <tbody>{comp_rows}</tbody>
    </table>
  </div>

  <h2>III. System Architecture</h2>
  <p>AURA enforces strict separation across five planes (Fig. 1). Every user message enters through the React + TypeScript single-chat workspace (or via the MCP stdio server for external LLM hosts), traverses FastAPI validation and request-ID middleware, and arrives at <span class="code">AuraHeadAgent</span>. The zero-LLM <span class="code">AuraInterruptManager</span> immediately intercepts <span class="code">STOP</span>, <span class="code">PAUSE</span>, and autonomy commands. Intent and follow-up routing then directs hardware, network, math, code, and status queries straight to the deterministic tool plane (Plane 4B), guaranteeing operation even when all LLM plugins are disabled. Open-ended queries pass through <span class="code">ProviderPluginManager</span> (Plane 4A) with DPAPI-encrypted keys and bounded retries.</p>

  <div class="span-all">
    <figure>
      <img src="{arch_uri}" alt="AURA Five-Plane Architecture"/>
      <figcaption><strong>Fig. 1.</strong> Five-plane dual-path system architecture of AURA v0.1, separating the optional AI reasoning path (Plane 4A) from the independent deterministic diagnostics and execution path (Plane 4B), with cryptographic isolation of API keys into Windows DPAPI.</figcaption>
    </figure>
  </div>

  <p class="no-indent">Fig. 2 decomposes AURA into six core processes (<span class="code">P1</span>–<span class="code">P6</span>) and five data stores (<span class="code">D1</span>–<span class="code">D5</span>). Crucially, raw provider API keys flow exclusively between <span class="code">P4</span> (Provider Plugin Manager) and <span class="code">D5</span> (Windows DPAPI Vault), never touching SQLite stores <span class="code">D1</span>–<span class="code">D4</span>, application logs, URL query parameters, or browser <span class="code">localStorage</span>.</p>

  <div class="span-all">
    <figure>
      <img src="{dfd1_uri}" alt="DFD Level 1 Subsystem Decomposition"/>
      <figcaption><strong>Fig. 2.</strong> Level 1 Data Flow Diagram showing subsystem decomposition (<span class="code">P1</span>–<span class="code">P6</span>), trust boundaries, and strict separation between SQLite persistence (<span class="code">D1</span>–<span class="code">D4</span>) and the Windows DPAPI credential vault (<span class="code">D5</span>).</figcaption>
    </figure>
  </div>

  <h2>IV. Formal Verification &amp; Reliability Model</h2>
  <h3>A. Six-State Claim Verification Semantics</h3>
  <p>Given an AI-generated response <em>A</em> and retrieved evidence set <em>E</em> (uploaded PDFs/TXT/MD, conversation history, deterministic evaluators), AURA extracts atomic claims <em>C = {{c<sub>1</sub>, …, c<sub>n</sub>}}</em>. Each claim receives a status in <em>{{SUPPORTED, CONTRADICTED, INSUFFICIENT_EVIDENCE, CONTEXT_CONFLICT, UNVERIFIABLE, NOT_APPLICABLE}}</em>. Absence of contradiction never implies support:</p>
  <div class="eq">
    <span>v(c<sub>i</sub>) = INSUFFICIENT_EVIDENCE &nbsp;&hArr;&nbsp; support(c<sub>i</sub>, E) = &empty; &and; contradict(c<sub>i</sub>, E) = &empty;</span>
    <span class="eq-num">(1)</span>
  </div>

  <h3>B. Objective Post-Action Verification Invariant</h3>
  <p>For any approved action sequence <em>S = [a<sub>1</sub>, …, a<sub>k</sub>]</em> executing under objective type <em>&tau;</em>, let <em>exec(S) &isin; {{0, 1}}</em> indicate whether all allowlisted tool calls returned successfully, and let <em>verify(&tau;) &isin; {{0, 1}}</em> denote an independent post-action probe of the target state (e.g., <span class="code">Present = true &and; Problem &ne; 45</span> for <span class="code">camera_repair</span>):</p>
  <div class="eq">
    <span>status(T) = FAILED if exec(S)=0; &nbsp; PARTIALLY_RESOLVED if exec(S)=1 &and; verify(&tau;)=0; &nbsp; RESOLVED_VERIFIED if exec(S)=1 &and; verify(&tau;)=1</span>
    <span class="eq-num">(2)</span>
  </div>

  <h3>C. Optional GPU Energy Estimation (ISO/IEC 21031 Aligned)</h3>
  <p>Consistent with ISO/IEC 21031 (SCI) transparency principles [19], <span class="code">system_health.py</span> derives GPU-only energy and carbon strictly labeled as an <strong>ESTIMATE</strong> from measured NVIDIA power draw <em>P<sub>GPU</sub></em> (watts via <span class="code">nvidia-smi</span>) over duration <em>t</em> (hours) and configurable grid carbon intensity <em>I<sub>grid</sub></em> (default 0.475 kg CO<sub>2</sub>/kWh):</p>
  <div class="eq">
    <span>E<sub>GPU</sub> = (P<sub>GPU</sub> / 1000) &middot; t &nbsp;[kWh], &nbsp;&nbsp; C<sub>GPU</sub> = E<sub>GPU</sub> &middot; I<sub>grid</sub> &nbsp;[kg CO<sub>2</sub>]</span>
    <span class="eq-num">(3)</span>
  </div>

  <div class="span-all">
    <figure>
      <img src="{sm_uri}" alt="Task Lifecycle and Honest Verification State Machine"/>
      <figcaption><strong>Fig. 3.</strong> Task lifecycle and honest verification state machine enforcing strict separation between action execution (<span class="code">ACTION_COMPLETED</span>), unresolved/partial outcomes (<span class="code">PARTIALLY_RESOLVED</span>), verified completion (<span class="code">RESOLVED_VERIFIED</span>), cancellation, and zero-LLM <span class="code">FROZEN</span> interruption.</figcaption>
    </figure>
  </div>

  <h2>V. Security, DPAPI Vault &amp; Provider Validation</h2>
  <p>Six LLM plugins (<span class="code">ollama</span>, <span class="code">openai</span>, <span class="code">anthropic</span>, <span class="code">gemini</span>, <span class="code">openrouter</span>, <span class="code">openai-compatible</span>) share the abstract <span class="code">LLMProvider</span> interface. All cloud plugins remain <span class="code">OFF</span> by default. When a user supplies an API key, <span class="code">CredentialStore</span> encrypts it using Windows DPAPI (<span class="code">CryptProtectData</span>) [17] bound to the local Windows account, returning only a non-reversible mask (e.g., <span class="code">AQ••••kKrw</span>).</p>
  <p>Crucially, AURA prohibits marking a provider as <span class="code">connected_working</span> solely because <span class="code">GET /models</span> returned HTTP 200. Instead, <span class="code">test_provider()</span> executes a four-stage live check: (1) credential retrieval, (2) authentication and chat-model discovery, (3) selected model presence validation, and (4) a real tiny generation call (<span class="code">"Reply with the single word OK."</span>). Gemini requests transmit the key using the <span class="code">x-goog-api-key</span> HTTP header rather than query parameters, preventing secret leakage into HTTP access logs. Failures are mapped into structured error records containing <span class="code">provider</span>, <span class="code">model</span>, <span class="code">category</span>, <span class="code">http_status</span>, redacted <span class="code">safe_message</span>, <span class="code">retryable</span>, and <span class="code">suggested_resolution</span>. Only transient failures (rate limit 429, 5xx, timeout) trigger bounded retries.</p>

  <div class="span-all">
    <figure>
      <img src="{seq_uri}" alt="UML Sequence Diagram for Camera Repair Verification"/>
      <figcaption><strong>Fig. 4.</strong> UML Sequence diagram illustrating honest camera diagnosis, user-approved launching of Device Manager and Camera Settings, mandatory post-action PnP re-enumeration, and <span class="code">PARTIALLY_RESOLVED</span> reporting when Windows Error 45 persists.</figcaption>
    </figure>
  </div>

  <h2>VI. Experimental Results &amp; Live Case Studies</h2>
  <p>All measurements were recorded on the physical target laptop: <strong>HP Victus 15-fa0xxx</strong> (BIOS <span class="code">F.28</span>), Windows 11 Home Single Language (Build <span class="code">26200</span>), Intel Core i5-12450H (8C/12T), 15.68 GB RAM (~0.5–0.7 GB free during multitasking), NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB VRAM), Python 3.10.11, and Node.js v22.19.0.</p>

  <h3>A. Live Gemini Provider Debugging Study</h3>
  <p>Using a real user-supplied Gemini API key stored in DPAPI, <span class="code">GET /models</span> succeeded with HTTP 200 (50 entries), yet chat calls repeatedly failed with generic <span class="code">ModelProviderError</span> exceptions. Probing individual <span class="code">generateContent</span> endpoints exposed the true root cause summarized in Table II: <span class="code">gemini-2.0-flash</span>, <span class="code">gemini-2.5-flash</span>, and <span class="code">gemini-2.5-flash-lite</span> returned HTTP 404 NOT_FOUND (retired/deprecated), while <span class="code">gemini-3.5-flash-lite</span> succeeded in 930–1,495 ms. Updating the default model and enforcing the four-stage test restored live end-to-end chat in 1,347.3 ms.</p>

  <table>
    <caption>TABLE II. Live Gemini Generation Probe (Redacted DPAPI Key)</caption>
    <thead>
      <tr><th>Model ID</th><th>HTTP Outcome</th><th>Observation</th><th>Latency</th></tr>
    </thead>
    <tbody>{gem_rows}</tbody>
  </table>

  <h3>B. HP Victus Camera Error 45 &amp; Deep Network Diagnostics</h3>
  <p>Live PnP enumeration detected <span class="code">HP Wide Vision HD Camera</span> (<span class="code">USB\VID_0408&amp;PID_5482&amp;MI_00\6&amp;8323D14&amp;0&amp;0000</span>) with Status <span class="code">Unknown</span>, Problem Code <strong>45</strong> (<span class="code">CM_PROB_PHANTOM</span>), and <span class="code">Present: false</span>, while services (<span class="code">camsvc</span>, <span class="code">FrameServer</span>, <span class="code">FrameServerMonitor</span>) were <span class="code">Running</span> and privacy consent keys were all <span class="code">Allow</span>. Post-fix approval of the Device Manager &amp; Camera Settings card triggered mandatory re-enumeration and returned <span class="code">PARTIALLY_RESOLVED</span> (<span class="code">verified=False</span>). Independently, Wi-Fi inspection identified <span class="code">Intel(R) Wi-Fi 6E AX211 160MHz</span> (5 GHz, ch 149, 75% signal, DNS probe 101–145 ms) while separating local hardware vendor from external public-IP/ASN ISP lookup (<span class="code">ipinfo.io/json</span>, P3).</p>

  <div class="span-all">
    <div class="fig-pair">
      <figure>
        <img src="{shot_home_uri}" alt="AURA One-Chat Home Screen"/>
        <figcaption><strong>Fig. 5.</strong> Live AURA One-Chat interface (Light + Glassmorphism + Aurora) with history sidebar, voice controls, and starter prompts.</figcaption>
      </figure>
      <figure>
        <img src="{shot_cam_uri}" alt="AURA Camera Approval Card"/>
        <figcaption><strong>Fig. 6.</strong> Honest Error 45 follow-up explaining hardware limits alongside an inline <span class="code">ApprovalCard</span> before launching system tools.</figcaption>
      </figure>
    </div>
  </div>

  <div class="span-all">
    <table>
      <caption>TABLE III. Summary of Automated Verification, Live Checks, and Codebase Metrics</caption>
      <thead>
        <tr><th>Verification Check</th><th>Scope</th><th>Measured Outcome</th></tr>
      </thead>
      <tbody>{res_rows}</tbody>
    </table>
  </div>

  <h3>C. Risk Mitigation Summary (RMMM)</h3>
  <table>
    <caption>TABLE IV. Principal Technical and Security Risks Mitigated in AURA v0.1</caption>
    <thead>
      <tr><th>ID</th><th>Risk</th><th>L / I</th><th>Implemented Mitigation</th></tr>
    </thead>
    <tbody>{risk_rows}</tbody>
  </table>

  <h2>VII. Limitations, Conclusion &amp; Future Work</h2>
  <p>Four honest constraints remain: (1) only <span class="code">WindowsAdapter</span> is implemented and verified on physical hardware—macOS and Linux adapters are non-fabricating stubs; (2) outbound sandbox TLS (<span class="code">SEC_E_UNTRUSTED_ROOT</span>) prevented direct cloning of external reference repositories; (3) the 40-item seed benchmark validates deterministic pipeline correctness rather than open-domain hallucination recall (FEVER/TruthfulQA/HaluEval evaluations are planned for v0.2); and (4) native Windows system-tray minimization (Tauri/Electron) and consent-gated neural voice cloning remain roadmap items.</p>
  <p>Overall, AURA v0.1 demonstrates that dependable AI assistants require rigorous systems discipline: decoupling deterministic diagnostics from fragile LLM APIs, encrypting credentials via OS-backed DPAPI and HTTP headers, refusing to display <span class="code">Connected</span> without a live generation response, and enforcing post-action objective verification before declaring any problem solved.</p>

  <p class="ack"><strong><em>Acknowledgment</em>—</strong>The authors thank the Department of Computer Science &amp; Engineering at Bharatiya Vidya Bhavan's Sardar Patel Institute of Technology (S.P.I.T.), Mumbai, for academic guidance and engineering review support.</p>

  <h2>References</h2>
  {ref_items}

</div>
</body>
</html>
"""


def build_docx() -> Path:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.70)
        section.right_margin = Inches(0.70)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10)
    normal.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    def add_heading(text: str, level: int = 1) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(11 if level == 1 else 7)
        p.paragraph_format.space_after = Pt(3)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if level == 1 else WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(text.upper() if level == 1 else text)
        run.bold = True
        run.italic = (level == 2)
        run.font.name = "Times New Roman"
        run.font.size = Pt(11 if level == 1 else 10)
        run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    def add_body(text: str) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)

    def add_table(caption: str, headers: list[str], rows: list[tuple[str, ...]]) -> None:
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(7)
        cp.paragraph_format.space_after = Pt(2)
        cr = cp.add_run(caption)
        cr.bold = True
        cr.font.name = "Times New Roman"
        cr.font.size = Pt(8.5)

        t = doc.add_table(rows=1 + len(rows), cols=len(headers))
        t.style = "Light Grid Accent 1"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for c_idx, h in enumerate(headers):
            cell = t.rows[0].cells[c_idx]
            cell.text = h
            for run in cell.paragraphs[0].runs:
                run.bold = True
                run.font.name = "Times New Roman"
                run.font.size = Pt(8)
        for r_idx, row in enumerate(rows):
            for c_idx, val in enumerate(row):
                cell = t.rows[r_idx + 1].cells[c_idx]
                cell.text = val
                for run in cell.paragraphs[0].runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(7.8)
        doc.add_paragraph().paragraph_format.space_after = Pt(3)

    def add_figure(path: Path, caption: str, width_in: float = 6.6) -> None:
        if not path.exists():
            return
        fp = doc.add_paragraph()
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.paragraph_format.space_before = Pt(6)
        fp.add_run().add_picture(str(path), width=Inches(width_in))
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_after = Pt(6)
        cr = cp.add_run(caption)
        cr.italic = True
        cr.font.name = "Times New Roman"
        cr.font.size = Pt(8.5)

    # Title
    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp.paragraph_format.space_after = Pt(8)
    tr = tp.add_run(TITLE)
    tr.bold = True
    tr.font.name = "Times New Roman"
    tr.font.size = Pt(17)

    # Authors Table
    at = doc.add_table(rows=1, cols=3)
    at.alignment = WD_TABLE_ALIGNMENT.CENTER
    for idx, (name, uid, loc) in enumerate(AUTHORS):
        p = at.rows[0].cells[idx].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rn = p.add_run(f"{name}\n")
        rn.bold = True
        rn.font.size = Pt(9.5)
        ru = p.add_run(f"{uid}\n{loc}")
        ru.italic = True
        ru.font.size = Pt(8.5)

    ap = doc.add_paragraph()
    ap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ap.paragraph_format.space_before = Pt(4)
    ap.paragraph_format.space_after = Pt(10)
    ar = ap.add_run(AFFILIATION)
    ar.italic = True
    ar.font.size = Pt(8.5)

    # Abstract & Keywords
    abp = doc.add_paragraph()
    abp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    ar1 = abp.add_run("Abstract— ")
    ar1.bold = True
    ar1.italic = True
    abp.add_run(ABSTRACT)

    kp = doc.add_paragraph()
    kp.paragraph_format.space_after = Pt(8)
    kr1 = kp.add_run("Index Terms— ")
    kr1.bold = True
    kr1.italic = True
    kr2 = kp.add_run(KEYWORDS)
    kr2.italic = True

    add_heading("I. Introduction", 1)
    add_body(
        "Large Language Models (LLMs) [1], [6], [7] have expanded rapidly from conversational chat into coding, "
        "document analysis, and desktop troubleshooting. Yet empirical surveys document persistent hallucinations, "
        "fabricated citations, arithmetic errors, indirect prompt injection [8], [9], and overconfident reasoning [4]. "
        "Simultaneously, desktop computer-use agents such as Microsoft Hybrid Computer Use (HCU) [11], Vercel "
        "agent-desktop [12], ThinkFlowLab openSkydive [13], Freefall [14], and Simular Agent S [15] expose OS controls "
        "to AI models while leaving three practical reliability defects unresolved: (1) fragile coupling to a single cloud "
        "model where retired model IDs break even local diagnostics; (2) opaque exception collapse hiding HTTP status codes "
        "and provider diagnostics; and (3) action-objective conflation where launching Device Manager is falsely marked "
        "'Done and verified!' despite unresolved hardware faults such as Windows Error 45 (CM_PROB_PHANTOM) [16]."
    )
    add_body(
        "AURA v0.1 resolves these defects through four contributions: dual-path orchestration separating optional LLM "
        "reasoning from independent deterministic tools; a four-stage live provider connection test backed by Windows "
        "DPAPI credential isolation [17] and header-based authentication (x-goog-api-key); an honest objective-verification "
        "state machine distinguishing ACTION_COMPLETED, PARTIALLY_RESOLVED, and RESOLVED_VERIFIED; and a unified "
        "one-chat React/TypeScript web workspace paired with an 8-tool MCP stdio JSON-RPC 2.0 server [10]."
    )

    add_heading("II. Related Work & Comparative Analysis", 1)
    add_body(
        "RAG [1] grounds outputs in retrieved documents but does not guarantee faithful synthesis. FActScore [2] decomposes "
        "text into atomic facts verified against Wikipedia, inspiring AURA's atomic claim extraction pipeline. SelfCheckGPT [3] "
        "uses multi-sample agreement, which is slow on laptops with constrained free RAM. Zheng et al. [5] document biases "
        "in LLM-as-a-judge scoring, motivating AURA's preference for deterministic arithmetic/AST evaluators and exact "
        "passage provenance. Table I contrasts AURA against representative reliability research and desktop agents."
    )
    add_table(
        "TABLE I. COMPARATIVE ANALYSIS OF AURA v0.1 AGAINST EXISTING SYSTEMS",
        ["Reference / System", "Primary Focus", "Local-First", "Deterministic Verify", "OS Hardware Diag", "Objective Re-Verify", "MCP"],
        TABLE_COMPARISON,
    )

    add_heading("III. System Architecture & Data Flows", 1)
    add_body(
        "AURA enforces five isolated planes: (1) Presentation & Integration (one-chat React UI, voice hook, instant STOP "
        "freeze, Models & Keys modal, Theme Studio, MCP stdio server); (2) API Routing & Security Gateway (FastAPI, CORS, "
        "X-Request-ID, prompt-injection scanning); (3) Head Agent Orchestrator (AuraHeadAgent, AuraInterruptManager, "
        "SolutionComparison); (4) Dual Core Engines separating the optional LLM reasoning plane (ProviderPluginManager, "
        "ModelGateway, ReliabilityPipeline) from the independent deterministic tool plane (camera, Wi-Fi/ISP, Bluetooth, "
        "SMART/battery/GPU, OSAdapter, safe_files); and (5) Persistence separating SQLite (10 tables in aura.db) from "
        "the Windows DPAPI vault (credentials.dpapi.json)."
    )
    add_figure(DIAG_DIR / "system_architecture.png", "Fig. 1. Five-plane dual-path system architecture of AURA v0.1.")
    add_figure(DIAG_DIR / "dfd_level1.png", "Fig. 2. Level 1 Data Flow Diagram showing P1-P6 and separated DPAPI store D5.")

    add_heading("IV. Formal Verification & Reliability Model", 1)
    add_body(
        "Equation (1) defines AURA's conservative evidence invariant: absence of contradiction never yields SUPPORTED.\n"
        "  (1)  v(c_i) = INSUFFICIENT_EVIDENCE  <=>  support(c_i, E) = empty  AND  contradict(c_i, E) = empty"
    )
    add_body(
        "Equation (2) enforces honest post-action verification for every approved task T:\n"
        "  (2)  status(T) = FAILED if exec(S)=0; PARTIALLY_RESOLVED if exec(S)=1 & verify(tau)=0; RESOLVED_VERIFIED if exec(S)=1 & verify(tau)=1"
    )
    add_body(
        "Equation (3) governs optional GPU-only energy and carbon estimation aligned with ISO/IEC 21031 (SCI) [19]:\n"
        "  (3)  E_GPU = (P_GPU / 1000) * t  [kWh];   C_GPU = E_GPU * I_grid  [kg CO2]  (explicitly labeled ESTIMATE)"
    )
    add_figure(DIAG_DIR / "verification_state_machine.png", "Fig. 3. Task lifecycle and honest verification state machine.")

    add_heading("V. Security, DPAPI Vault & Real Generation Testing", 1)
    add_body(
        "User API keys are encrypted via Windows DPAPI (CryptProtectData) [17] bound to the local Windows account, "
        "masked before UI display, and transmitted via HTTP headers (x-goog-api-key for Gemini) so credentials never "
        "leak into URLs, SQLite, browser localStorage, logs, or Git. A provider is marked connected_working only after "
        "passing all four live stages: credentials loaded, authentication & model discovery, selected model presence, "
        "and a real tiny generation request returning readable text."
    )
    add_figure(DIAG_DIR / "uml_sequence.png", "Fig. 4. UML Sequence diagram for honest camera approval and post-action verification.")

    add_heading("VI. Experimental Results & Live Case Studies", 1)
    add_body(
        "All live tests ran on HP Victus 15-fa0xxx (BIOS F.28), Windows 11 Build 26200, Intel Core i5-12450H (8C/12T), "
        "15.68 GB RAM, NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB VRAM), Python 3.10.11, and Node.js v22.19.0. "
        "Table II presents the live redacted Gemini generation probe confirming why gemini-2.0-flash failed with HTTP 404 "
        "while gemini-3.5-flash-lite succeeded in 930-1,495 ms."
    )
    add_table(
        "TABLE II. LIVE GEMINI GENERATION PROBE (REDACTED DPAPI KEY)",
        ["Model ID", "HTTP Outcome", "Observation", "Latency"],
        TABLE_GEMINI,
    )
    add_figure(SHOT_DIR / "01_home_one_chat.png", "Fig. 5. Live AURA One-Chat home workspace (Aurora Glassmorphism).", 5.8)
    add_figure(SHOT_DIR / "03_camera_approval_card.png", "Fig. 6. Honest Error 45 follow-up and inline ApprovalCard.", 5.8)
    add_table(
        "TABLE III. AUTOMATED VERIFICATION, LIVE CHECKS & CODEBASE METRICS",
        ["Verification Check", "Scope", "Measured Outcome"],
        TABLE_RESULTS,
    )
    add_table(
        "TABLE IV. PRINCIPAL RISKS MITIGATED IN AURA v0.1 (RMMM SUMMARY)",
        ["ID", "Risk", "L / I", "Implemented Mitigation"],
        TABLE_RISKS,
    )

    add_heading("VII. Limitations, Conclusion & Future Work", 1)
    add_body(
        "Four constraints remain explicitly disclosed: Windows is the only hardware-verified OS adapter (macOS/Linux are "
        "stubs); outbound sandbox TLS (SEC_E_UNTRUSTED_ROOT) prevented cloning external reference repos; the 40-item seed "
        "benchmark validates deterministic logic rather than open-domain hallucination recall; and native system-tray "
        "packaging (Tauri/Electron) plus consent-gated neural voice cloning remain planned future work. AURA v0.1 "
        "demonstrates that dependable agentic AI arises from isolating deterministic tools from LLM failures, validating "
        "real generation, securing credentials via DPAPI, and enforcing honest post-action objective verification."
    )

    add_heading("References", 1)
    for ref in load_references():
        rp = doc.add_paragraph()
        rp.paragraph_format.left_indent = Inches(0.28)
        rp.paragraph_format.first_line_indent = Inches(-0.28)
        rp.paragraph_format.space_after = Pt(2.5)
        rr = rp.add_run(ref)
        rr.font.name = "Times New Roman"
        rr.font.size = Pt(8.3)

    out_docx = PAPER_DIR / "AURA_IEEE_Conference_Paper.docx"
    doc.save(str(out_docx))
    return out_docx


def build_pdf() -> Path:
    html_path = PAPER_DIR / "_paper_print.html"
    pdf_path = PAPER_DIR / "AURA_IEEE_Conference_Paper.pdf"
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    html_path.write_text(build_pdf_html(), encoding="utf-8")
    cmd = [
        str(EDGE_EXE),
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        f"--user-data-dir={PROFILE_DIR}",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    html_path.unlink(missing_ok=True)
    print(f"PDF build exit={res.returncode} size={pdf_path.stat().st_size if pdf_path.exists() else 0:,} bytes")
    return pdf_path


def main() -> None:
    pdf_path = build_pdf()
    docx_path = build_docx()
    print(f"DOCX build size={docx_path.stat().st_size:,} bytes")
    print(f"DONE: {pdf_path.name} & {docx_path.name}")


if __name__ == "__main__":
    main()
