"""Generate crisp, publication-grade HTML/SVG architecture, DFD, UML, and ER diagrams as 2x PNGs.

Uses Microsoft Edge headless rendering (--screenshot) so zero third-party Python
imaging dependencies (matplotlib/PIL/cairosvg) are required and every label is
vector-sharp with zero spelling errors.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
HTML_DIR = OUT_DIR / "_html_src"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
PROFILE_DIR = Path(r"D:\caches\tmp\edge_diagrams")

BASE_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #f8fafc;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    color: #0f172a;
    width: 1400px;
    padding: 28px 34px;
  }
  .frame {
    background: #ffffff;
    border: 1.5px solid #cbd5e1;
    border-radius: 14px;
    padding: 22px 26px 18px 26px;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.06);
  }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    border-bottom: 2px solid #0f172a;
    padding-bottom: 10px;
    margin-bottom: 16px;
  }
  .title { font-size: 21px; font-weight: 700; letter-spacing: -0.02em; color: #0f172a; }
  .subtitle { font-size: 12px; font-weight: 600; color: #475569; text-transform: uppercase; letter-spacing: 0.06em; }
  svg { width: 100%; height: auto; display: block; }
  .footer {
    margin-top: 10px;
    padding-top: 8px;
    border-top: 1px solid #e2e8f0;
    font-size: 11px;
    color: #64748b;
    display: flex;
    justify-content: space-between;
  }
"""


def _wrap_html(title: str, subtitle: str, svg_body: str, width: int, height: int, fig_label: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>{BASE_CSS}</style>
</head>
<body>
  <div class="frame">
    <div class="header">
      <div class="title">{title}</div>
      <div class="subtitle">{subtitle}</div>
    </div>
    <svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
        </marker>
        <marker id="arrowBlue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#4f46e5"/>
        </marker>
        <marker id="arrowTeal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#0d9488"/>
        </marker>
        <marker id="arrowAmber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#b45309"/>
        </marker>
        <marker id="arrowRed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#be123c"/>
        </marker>
        <marker id="hollowTriangle" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="10" markerHeight="10" orient="auto">
          <path d="M 1 1 L 11 6 L 1 11 z" fill="#ffffff" stroke="#334155" stroke-width="1.5"/>
        </marker>
      </defs>
      {svg_body}
    </svg>
    <div class="footer">
      <span>{fig_label}</span>
      <span>AURA v0.1 — Autonomous Universal Reasoning &amp; Action | S.P.I.T. CSE</span>
    </div>
  </div>
</body>
</html>"""


def _box(x: int, y: int, w: int, h: int, fill: str, stroke: str, title: str, lines: list[str] | None = None, rx: int = 8, title_color: str = "#0f172a") -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>',
        f'<text x="{x + w / 2}" y="{y + 19}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{title_color}">{title}</text>',
    ]
    if lines:
        step = 13.5 if h <= 60 else 15.0
        start_y = y + 34 if h <= 60 else y + 37
        for i, line in enumerate(lines):
            parts.append(
                f'<text x="{x + w / 2}" y="{start_y + i * step:.1f}" text-anchor="middle" font-size="10.4" fill="#334155">{line}</text>'
            )
    return "\n".join(parts)


def _layer_band(x: int, y: int, w: int, h: int, label: str, fill: str, stroke: str, label_color: str) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.4" stroke-dasharray="6,3"/>'
        f'<text x="{x + 14}" y="{y + 18}" font-size="10.5" font-weight="700" fill="{label_color}" letter-spacing="0.06em">{label}</text>'
    )


def _class_box(x: int, y: int, w: int, title: str, attrs: list[str], methods: list[str], header_fill: str = "#eef2ff", stroke: str = "#4f46e5") -> str:
    h_head = 28
    h_attr = max(18, len(attrs) * 15 + 10)
    h_meth = max(18, len(methods) * 15 + 10)
    h_tot = h_head + h_attr + h_meth
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h_tot}" rx="6" fill="#ffffff" stroke="{stroke}" stroke-width="1.6"/>',
        f'<rect x="{x}" y="{y}" width="{w}" height="{h_head}" rx="6" fill="{header_fill}" stroke="{stroke}" stroke-width="1.6"/>',
        f'<rect x="{x}" y="{y + h_head - 6}" width="{w}" height="6" fill="{header_fill}" stroke="none"/>',
        f'<line x1="{x}" y1="{y + h_head}" x2="{x + w}" y2="{y + h_head}" stroke="{stroke}" stroke-width="1.2"/>',
        f'<text x="{x + w / 2}" y="{y + 19}" text-anchor="middle" font-size="12" font-weight="700" fill="#0f172a">{title}</text>',
    ]
    for i, a in enumerate(attrs):
        out.append(f'<text x="{x + 8}" y="{y + h_head + 15 + i * 15}" font-size="10" font-family="Consolas, monospace" fill="#334155">{a}</text>')
    y2 = y + h_head + h_attr
    out.append(f'<line x1="{x}" y1="{y2}" x2="{x + w}" y2="{y2}" stroke="{stroke}" stroke-width="1.0"/>')
    for i, m in enumerate(methods):
        out.append(f'<text x="{x + 8}" y="{y2 + 15 + i * 15}" font-size="10" font-family="Consolas, monospace" fill="#0f172a">{m}</text>')
    return "\n".join(out)


def build_system_architecture() -> tuple[str, int, int]:
    W, H = 1320, 740
    svg = []
    # Layer 1: Presentation
    svg.append(_layer_band(15, 12, 1290, 98, "1. PRESENTATION & INTEGRATION PLANE", "#f0f9ff", "#0284c7", "#0369a1"))
    svg.append(_box(40, 38, 300, 60, "#ffffff", "#0284c7", "One-Chat Web App (React + TS)", ["ChatGPT-style History • Voice • Attach", "Live Steps • Approval Cards • 240 Themes"]))
    svg.append(_box(365, 38, 280, 60, "#ffffff", "#0284c7", "Models & Keys Modal", ["DPAPI Key Vault • ON/OFF Plugins", "4-Stage Real Generation Test UI"]))
    svg.append(_box(670, 38, 280, 60, "#ffffff", "#0284c7", "Voice & Interrupt Hook", ["Web Speech API • Continuous Live", "Instant STOP Phrase Interceptor"]))
    svg.append(_box(975, 38, 310, 60, "#ffffff", "#0284c7", "External LLM Hosts (MCP)", ["Stdio JSON-RPC 2.0 Server", "8 Read-Only Verification & Diag Tools"]))

    # Arrows Layer 1 -> Layer 2
    svg.append('<line x1="340" y1="110" x2="340" y2="140" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>')
    svg.append('<text x="352" y="130" font-size="10" fill="#475569">HTTP / REST / JSON</text>')
    svg.append('<line x1="1130" y1="110" x2="1130" y2="140" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>')
    svg.append('<text x="1038" y="130" font-size="10" fill="#475569">MCP stdio</text>')

    # Layer 2: API Gateway
    svg.append(_layer_band(15, 140, 1290, 92, "2. API ROUTING & SECURITY GATEWAY (FASTAPI • PYTHON 3.10)", "#eef2ff", "#4f46e5", "#4338ca"))
    svg.append(_box(40, 166, 220, 54, "#ffffff", "#4f46e5", "agent.py", ["/agent/message • approve", "freeze • resume • autonomy"]))
    svg.append(_box(278, 166, 200, 54, "#ffffff", "#4f46e5", "providers.py", ["/providers • connect", "PATCH • test • delete key"]))
    svg.append(_box(496, 166, 230, 54, "#ffffff", "#4f46e5", "reliability.py / docs", ["/verify • /documents", "/reports • /chat"]))
    svg.append(_box(744, 166, 250, 54, "#ffffff", "#4f46e5", "platform.py / health", ["/diagnostics • /taxonomy", "/telemetry/machina • /health"]))
    svg.append(_box(1012, 166, 273, 54, "#fef2f2", "#be123c", "Security & Policy Guard", ["CORS • Request-ID • Safe Errors", "Prompt Injection & Redaction"], title_color="#9f1239"))

    # Arrows Layer 2 -> Layer 3
    svg.append('<line x1="400" y1="232" x2="400" y2="262" stroke="#4f46e5" stroke-width="1.8" marker-end="url(#arrowBlue)"/>')
    svg.append('<line x1="920" y1="232" x2="920" y2="262" stroke="#0d9488" stroke-width="1.8" marker-end="url(#arrowTeal)"/>')

    # Layer 3: Head Agent Orchestrator
    svg.append(_layer_band(15, 262, 1290, 114, "3. AURA HEAD AGENT ORCHESTRATOR — DUAL EXECUTION PATH", "#f5f3ff", "#7c3aed", "#6d28d9"))
    svg.append(_box(40, 290, 355, 74, "#ffffff", "#7c3aed", "AuraHeadAgent (head_agent.py)", ["Intent & Follow-Up Context Resolution", "Dynamic Step Trace • Approval Card Builder", "Honest Post-Action Objective Re-Verification"]))
    svg.append(_box(418, 290, 230, 74, "#fffbeb", "#b45309", "AuraInterruptManager", ["Priority Zero-LLM STOP/Freeze", "4-Level Autonomy Policy", "STRICT • GUIDED • TRUSTED • TURBO"], title_color="#92400e"))
    svg.append(_box(670, 290, 285, 74, "#ecfdf5", "#0d9488", "SolutionComparison Engine", ["Multi-Option Evidence Ranking", "Risk • Reversibility • Time • Cost", "No Blind Driver Reinstalls"], title_color="#0f766e"))
    svg.append(_box(978, 290, 307, 74, "#f8fafc", "#475569", "Independent Tool Path Guarantee", ["Zero LLM Dependency for Diagnostics", "Camera • Wi-Fi • BT • SSD • RAM • Battery", "Deterministic Fallback Explanations"]))

    # Layer 4: Core Engines (split left = AI/Reliability, right = Diagnostics/OS)
    svg.append(_layer_band(15, 404, 635, 168, "4A. AI REASONING & RELIABILITY PLANE", "#eef2ff", "#4f46e5", "#4338ca"))
    svg.append(_box(35, 432, 285, 58, "#ffffff", "#4f46e5", "ProviderPluginManager", ["4-Stage Real Test • Role Routing", "Structured HTTP Error Classification"]))
    svg.append(_box(340, 432, 290, 58, "#ffffff", "#4f46e5", "ModelGateway & Privacy Router", ["Local-First Default • Bounded Retries", "Ollama • Gemini • OpenAI • Claude • OR"]))
    svg.append(_box(35, 502, 285, 58, "#ffffff", "#4f46e5", "ReliabilityPipeline", ["Claim Extract • Classify • Verify", "Math/AST Determinism • Revise"]))
    svg.append(_box(340, 502, 290, 58, "#ffffff", "#4f46e5", "Knowledge & Evidence Store", ["TXT/MD/PDF Chunking • Provenance", "Lexical Retrieval • Conflict Check"]))

    svg.append(_layer_band(670, 404, 635, 168, "4B. DETERMINISTIC DIAGNOSTICS & EXECUTION PLANE", "#f0fdfa", "#0d9488", "#0f766e"))
    svg.append(_box(690, 432, 290, 58, "#ffffff", "#0d9488", "Windows Read-Only Collectors", ["camera.py • wifi.py (+P3 ISP) • bluetooth.py", "system_health.py (SMART/Battery/GPU)"]))
    svg.append(_box(1000, 432, 285, 58, "#ffffff", "#0d9488", "OSAdapter Abstraction", ["WindowsAdapter (Allowlisted Apps)", "macOS / Linux Honest Stubs"]))
    svg.append(_box(690, 502, 290, 58, "#ffffff", "#0d9488", "DiagnosticEngine & Taxonomy", ["32 Domains • 17 Root Causes", "AST/Traceback • Agent Auditor • MACHINA"]))
    svg.append(_box(1000, 502, 285, 58, "#ffffff", "#0d9488", "Safe File & Consequence Engine", ["Scoped Documents/Downloads/Desktop", "P0–P5 Permission Levels & Audit"]))

    # Arrows Layer 3 -> 4A & 4B
    svg.append('<line x1="260" y1="376" x2="260" y2="404" stroke="#4f46e5" stroke-width="1.8" marker-end="url(#arrowBlue)"/>')
    svg.append('<line x1="990" y1="376" x2="990" y2="404" stroke="#0d9488" stroke-width="1.8" marker-end="url(#arrowTeal)"/>')

    # Arrows Layer 4 -> 5
    svg.append('<line x1="330" y1="572" x2="330" y2="602" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>')
    svg.append('<line x1="990" y1="572" x2="990" y2="602" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)"/>')

    # Layer 5: Persistence & External Systems
    svg.append(_layer_band(15, 602, 1290, 118, "5. PERSISTENCE, CREDENTIAL VAULT & HOST / EXTERNAL SYSTEMS", "#f1f5f9", "#475569", "#334155"))
    svg.append(_box(40, 632, 290, 74, "#ffffff", "#334155", "SQLite (aura.db — D: Drive)", ["10 Tables: conversations, agent_tasks,", "documents, reports, audit_logs, providers", "ZERO raw API keys stored in SQLite"]))
    svg.append(_box(350, 632, 275, 74, "#fef2f2", "#be123c", "Windows DPAPI Key Vault", ["credentials.dpapi.json (User-Bound)", "CryptProtectData • Masked Preview Only", "x-goog-api-key Header Transmission"], title_color="#9f1239"))
    svg.append(_box(645, 632, 305, 74, "#ffffff", "#0d9488", "Local Runtime & Hardware", ["Ollama (127.0.0.1:11434, trust_env=False)", "Win11 CIM/PnP/netsh/nvidia-smi", "HP Victus Camera • AX211 Wi-Fi • BT"]))
    svg.append(_box(970, 632, 315, 74, "#fffbeb", "#b45309", "Authorized External Endpoints", ["Gemini / OpenAI / Claude / OpenRouter", "ipinfo.io/json (Explicit P3 ISP Lookup)", "Disabled Until User Opts In"], title_color="#92400e"))

    return _wrap_html("AURA System Architecture", "Five-Plane Dual-Path Design", "\n".join(svg), W, H, "Fig. 1 — End-to-end architecture separating the AI reasoning path from the independent deterministic tool path."), W, H


def build_dfd_level0() -> tuple[str, int, int]:
    W, H = 1320, 560
    svg = []
    # Central Process
    svg.append('<circle cx="660" cy="280" r="118" fill="#eef2ff" stroke="#4f46e5" stroke-width="2.6"/>')
    svg.append('<text x="660" y="256" text-anchor="middle" font-size="14" font-weight="700" fill="#4338ca">PROCESS 0.0</text>')
    svg.append('<text x="660" y="280" text-anchor="middle" font-size="18" font-weight="700" fill="#0f172a">AURA</text>')
    svg.append('<text x="660" y="301" text-anchor="middle" font-size="11.5" fill="#334155">Universal AI Reliability,</text>')
    svg.append('<text x="660" y="317" text-anchor="middle" font-size="11.5" fill="#334155">Diagnostics &amp; Agent Platform</text>')

    # External Entities
    svg.append(_box(40, 60, 260, 96, "#f0f9ff", "#0284c7", "End User (Web / Voice)", ["Text / Voice requests • File uploads", "Approval / Cancel / STOP commands", "API keys & privacy preferences"], rx=4))
    svg.append(_box(40, 390, 260, 96, "#f5f3ff", "#7c3aed", "External MCP Host", ["Claude / IDE / Agent Client", "Invokes 8 JSON-RPC tools", "Receives structured reports"], rx=4))
    svg.append(_box(1020, 50, 260, 96, "#fffbeb", "#b45309", "Cloud & Local LLM APIs", ["Ollama (local) • Google Gemini", "OpenAI • Anthropic • OpenRouter", "Only enabled providers called"], rx=4))
    svg.append(_box(1020, 232, 260, 96, "#f0fdfa", "#0d9488", "Windows OS & Hardware", ["PnP Camera • Wi-Fi • Bluetooth", "CIM/SMART/Battery • nvidia-smi", "Allowlisted apps & user folders"], rx=4))
    svg.append(_box(1020, 412, 260, 96, "#fef2f2", "#be123c", "Public Network / ISP API", ["ipinfo.io/json (P3 explicit)", "Official docs HTTP GET", "No saved passwords transmitted"], rx=4))

    # Flows
    flows = [
        (300, 92, 558, 212, "Task / Query / Files / Approvals / STOP", 385, 130, "#0284c7"),
        (555, 240, 300, 128, "Plain-English Answer, Live Steps, Spoken Reply", 370, 210, "#334155"),
        (300, 425, 558, 330, "MCP Tool Call (JSON-RPC)", 375, 395, "#7c3aed"),
        (572, 360, 300, 458, "Evidence-Grounded Report JSON", 385, 438, "#334155"),
        (762, 212, 1020, 88, "Redacted Prompt / x-goog-api-key", 890, 128, "#b45309"),
        (1020, 118, 770, 236, "Models List / Reply / HTTP Error", 900, 198, "#334155"),
        (778, 268, 1020, 268, "Read-Only Probes / Approved Launch", 899, 258, "#0d9488"),
        (1020, 294, 778, 294, "PnP / SMART / Driver / Window State", 899, 314, "#334155"),
        (764, 344, 1020, 444, "P3 Public IP / Docs GET", 895, 382, "#be123c"),
        (1020, 474, 750, 362, "ASN/ISP JSON / Doc Excerpt", 880, 442, "#334155"),
    ]
    for x1, y1, x2, y2, lbl, lx, ly, col in flows:
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="1.7" marker-end="url(#arrow)"/>')
        svg.append(f'<rect x="{lx - 96}" y="{ly - 11}" width="192" height="16" rx="3" fill="#ffffff" fill-opacity="0.9"/>')
        svg.append(f'<text x="{lx}" y="{ly + 1}" text-anchor="middle" font-size="9.6" font-weight="600" fill="{col}">{lbl}</text>')

    return _wrap_html("Data Flow Diagram — Level 0 (Context Diagram)", "External Boundary & Trust Flows", "\n".join(svg), W, H, "Fig. 2 — Level 0 DFD showing all external actors, trust boundaries, and bidirectional data flows entering and leaving AURA."), W, H


def build_dfd_level1() -> tuple[str, int, int]:
    W, H = 1320, 700
    svg = []
    # Top row: User -> P1 -> P2
    svg.append(_box(30, 40, 180, 72, "#f0f9ff", "#0284c7", "End User", ["Text / Voice / Files", "Approval / STOP"], rx=4))
    svg.append(_box(260, 30, 220, 90, "#eef2ff", "#4f46e5", "P1: Interrupt & Intent", ["Zero-LLM STOP check", "Autonomy & follow-up ctx", "Routes AI vs Tool path"], rx=22))
    svg.append(_box(540, 30, 220, 90, "#ecfdf5", "#0d9488", "P2: Deterministic Tools", ["Camera • Wi-Fi • ISP • BT", "SMART • RAM • Battery", "Safe file & AST checks"], rx=22))
    svg.append(_box(820, 30, 220, 90, "#f5f3ff", "#7c3aed", "P3: Reliability Pipeline", ["Atomic claim extraction", "Deterministic math/code", "Citation & conflict check"], rx=22))
    svg.append(_box(1090, 40, 200, 72, "#f0fdfa", "#0d9488", "Host OS / Hardware", ["Win11 CIM / PnP", "netsh / nvidia-smi"], rx=4))

    # Middle row: P4, P5, P6
    svg.append(_box(260, 240, 220, 92, "#fffbeb", "#b45309", "P4: Provider Plugin Mgr", ["4-stage real gen test", "Bounded retry / fallback", "HTTP error classification"], rx=22))
    svg.append(_box(540, 240, 220, 92, "#eef2ff", "#4f46e5", "P5: Approval & Exec", ["Builds ApprovalCard", "Runs allowlisted actions", "Audits every decision"], rx=22))
    svg.append(_box(820, 240, 220, 92, "#fef2f2", "#be123c", "P6: Objective Verifier", ["Distinguishes launch vs fix", "Re-enumerates Error 45", "Sets PARTIALLY_RESOLVED"], rx=22))
    svg.append(_box(1090, 248, 200, 74, "#fffbeb", "#b45309", "LLM APIs / Ollama", ["Gemini • OpenAI • Claude", "OpenRouter • Local Ollama"], rx=4))

    # Bottom row: Data Stores D1-D5
    stores = [
        (30, 520, 235, 68, "D1: conversations & messages", "Persistent chat history & metadata"),
        (290, 520, 235, 68, "D2: agent_tasks & audit_logs", "Task states, approvals & traces"),
        (550, 520, 235, 68, "D3: documents & chunks", "Uploaded TXT/MD/PDF provenance"),
        (810, 520, 235, 68, "D4: provider_connections", "Enabled/model/status (NO raw keys)"),
        (1070, 520, 220, 68, "D5: DPAPI Credential Vault", "credentials.dpapi.json (encrypted)"),
    ]
    for x, y, w, h, title, desc in stores:
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#f8fafc" stroke="#334155" stroke-width="1.5"/>')
        svg.append(f'<line x1="{x}" y1="{y}" x2="{x + w}" y2="{y}" stroke="#334155" stroke-width="2.4"/>')
        svg.append(f'<line x1="{x}" y1="{y + h}" x2="{x + w}" y2="{y + h}" stroke="#334155" stroke-width="2.4"/>')
        svg.append(f'<text x="{x + w / 2}" y="{y + 28}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0f172a">{title}</text>')
        svg.append(f'<text x="{x + w / 2}" y="{y + 48}" text-anchor="middle" font-size="10" fill="#475569">{desc}</text>')

    # Arrows
    conns = [
        (210, 75, 260, 75, "#0284c7", "arrow"),
        (480, 75, 540, 75, "#0d9488", "arrowTeal"),
        (480, 105, 820, 75, "#7c3aed", "arrowBlue"),
        (760, 75, 1090, 75, "#0d9488", "arrowTeal"),
        (370, 120, 370, 240, "#b45309", "arrowAmber"),
        (650, 120, 650, 240, "#4f46e5", "arrowBlue"),
        (760, 286, 820, 286, "#be123c", "arrowRed"),
        (480, 286, 540, 286, "#334155", "arrow"),
        (480, 255, 1090, 270, "#b45309", "arrowAmber"),
        (930, 240, 1090, 100, "#be123c", "arrowRed"),
        # Store flows
        (300, 120, 145, 520, "#475569", "arrow"),
        (650, 332, 405, 520, "#475569", "arrow"),
        (930, 332, 445, 520, "#be123c", "arrowRed"),
        (930, 120, 665, 520, "#7c3aed", "arrowBlue"),
        (370, 332, 910, 520, "#b45309", "arrowAmber"),
        (420, 332, 1170, 520, "#be123c", "arrowRed"),
    ]
    for x1, y1, x2, y2, col, m in conns:
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="1.4" stroke-opacity="0.85" marker-end="url(#{m})"/>')

    # Legend note
    svg.append(_box(30, 616, 1260, 56, "#f8fafc", "#cbd5e1", "Key Architectural Invariant", ["Raw provider API keys flow exclusively between P4 (Provider Plugin Manager) and D5 (Windows DPAPI Vault) — never into D1, D2, D3, or D4 (SQLite), logs, or browser storage."]))
    return _wrap_html("Data Flow Diagram — Level 1 (Subsystem Decomposition)", "Processes P1–P6 & Data Stores D1–D5", "\n".join(svg), W, H, "Fig. 3 — Level 1 DFD illustrating process decomposition, dual AI/deterministic routing, post-action verification, and separated DPAPI key storage."), W, H


def build_uml_use_case() -> tuple[str, int, int]:
    W, H = 1320, 700
    svg = []
    # System boundary
    svg.append('<rect x="255" y="24" width="810" height="648" rx="14" fill="#f8fafc" stroke="#334155" stroke-width="2"/>')
    svg.append('<text x="660" y="52" text-anchor="middle" font-size="14" font-weight="700" fill="#0f172a">AURA Platform Boundary</text>')

    def actor(x: int, y: int, label: str, sub: str = "") -> str:
        return (
            f'<circle cx="{x}" cy="{y}" r="16" fill="#eef2ff" stroke="#334155" stroke-width="2"/>'
            f'<line x1="{x}" y1="{y + 16}" x2="{x}" y2="{y + 52}" stroke="#334155" stroke-width="2"/>'
            f'<line x1="{x - 22}" y1="{y + 28}" x2="{x + 22}" y2="{y + 28}" stroke="#334155" stroke-width="2"/>'
            f'<line x1="{x}" y1="{y + 52}" x2="{x - 18}" y2="{y + 78}" stroke="#334155" stroke-width="2"/>'
            f'<line x1="{x}" y1="{y + 52}" x2="{x + 18}" y2="{y + 78}" stroke="#334155" stroke-width="2"/>'
            f'<text x="{x}" y="{y + 98}" text-anchor="middle" font-size="12" font-weight="700" fill="#0f172a">{label}</text>'
            + (f'<text x="{x}" y="{y + 114}" text-anchor="middle" font-size="10" fill="#475569">{sub}</text>' if sub else "")
        )

    def uc(cx: int, cy: int, rx: int, ry: int, label: str, fill: str = "#ffffff", stroke: str = "#4f46e5") -> str:
        return (
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
            f'<text x="{cx}" y="{cy + 4}" text-anchor="middle" font-size="11.2" font-weight="600" fill="#0f172a">{label}</text>'
        )

    # Actors
    svg.append(actor(120, 140, "End User", "(Text / Voice)"))
    svg.append(actor(120, 440, "Power User / Dev", "(MCP / Debugging)"))
    svg.append(actor(1195, 160, "LLM Provider API", "(Gemini / OpenAI / Ollama)"))
    svg.append(actor(1195, 440, "Windows Host OS", "(PnP / CIM / Apps)"))

    # Use Cases left/center/right columns
    cases = [
        ("uc1", 460, 110, 145, 28, "Converse via One-Chat & Voice", "#ffffff", "#0284c7"),
        ("uc2", 460, 185, 145, 28, "Manage Chat History & Search", "#ffffff", "#0284c7"),
        ("uc3", 460, 260, 145, 28, "Connect & Test API Key Plugins", "#fffbeb", "#b45309"),
        ("uc4", 460, 335, 145, 28, "Diagnose Camera / Wi-Fi / BT / SSD", "#f0fdfa", "#0d9488"),
        ("uc5", 460, 410, 145, 28, "Approve or Cancel Risky Actions", "#fef2f2", "#be123c"),
        ("uc6", 460, 485, 145, 28, "Verify AI Claims & Documents", "#eef2ff", "#4f46e5"),
        ("uc7", 460, 560, 145, 28, "Audit Python AST / Agent Traces", "#eef2ff", "#4f46e5"),
        ("uc8", 460, 628, 145, 25, "Customize Themes (240 combos)", "#f8fafc", "#64748b"),
        # Included / secondary use cases
        ("uc9", 830, 150, 145, 28, "Fallback to Healthy Model", "#fffbeb", "#b45309"),
        ("uc10", 830, 240, 145, 28, "Run 4-Stage Generation Test", "#fffbeb", "#b45309"),
        ("uc11", 830, 360, 145, 28, "Re-Verify Objective Post-Action", "#fef2f2", "#be123c"),
        ("uc12", 830, 465, 145, 28, "Instant STOP / 1.0s Freeze", "#fef2f2", "#be123c"),
        ("uc13", 830, 560, 145, 28, "Invoke 8 MCP JSON-RPC Tools", "#f5f3ff", "#7c3aed"),
    ]
    for _, cx, cy, rx, ry, lbl, fill, st in cases:
        svg.append(uc(cx, cy, rx, ry, lbl, fill, st))

    # Associations
    for cy in (110, 185, 260, 335, 410, 485, 628):
        svg.append(f'<line x1="150" y1="185" x2="315" y2="{cy}" stroke="#475569" stroke-width="1.2"/>')
    for cy in (485, 560):
        svg.append(f'<line x1="150" y1="480" x2="315" y2="{cy}" stroke="#475569" stroke-width="1.2"/>')
    svg.append('<line x1="150" y1="490" x2="685" y2="560" stroke="#7c3aed" stroke-width="1.2" stroke-dasharray="4,3"/>')

    # Right actor links
    svg.append('<line x1="975" y1="150" x2="1165" y2="195" stroke="#b45309" stroke-width="1.3"/>')
    svg.append('<line x1="975" y1="240" x2="1165" y2="205" stroke="#b45309" stroke-width="1.3"/>')
    svg.append('<line x1="605" y1="335" x2="1165" y2="475" stroke="#0d9488" stroke-width="1.3"/>')
    svg.append('<line x1="975" y1="360" x2="1165" y2="465" stroke="#be123c" stroke-width="1.3"/>')

    # <<include>> / <<extend>>
    rels = [
        (605, 110, 685, 148, "&laquo;extend&raquo;"),
        (605, 260, 685, 240, "&laquo;include&raquo;"),
        (605, 410, 685, 360, "&laquo;include&raquo;"),
        (605, 110, 685, 465, "&laquo;extend&raquo;"),
    ]
    for x1, y1, x2, y2, tag in rels:
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#334155" stroke-width="1.2" stroke-dasharray="5,3" marker-end="url(#arrow)"/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 4
        svg.append(f'<text x="{mx}" y="{my}" text-anchor="middle" font-size="9.5" font-style="italic" fill="#334155">{tag}</text>')

    return _wrap_html("UML Use Case Diagram", "Actors, Capabilities & Safety Extensions", "\n".join(svg), W, H, "Fig. 4 — UML Use Case diagram capturing user, developer/MCP, LLM provider, and host OS interactions with <<include>> and <<extend>> rules."), W, H


def build_uml_class() -> tuple[str, int, int]:
    W, H = 1320, 740
    svg = []
    svg.append(_class_box(30, 30, 295, "AuraHeadAgent", [
        "- settings: Settings",
        "- store: AuraStore",
        "- gateway: ModelGateway",
        "- plugin_manager: ProviderPluginManager",
        "- interrupt: AuraInterruptManager",
        "- os_adapter: OSAdapter",
    ], [
        "+ handle_message(conv_id, text)",
        "+ resolve_approval(task_id, approved)",
        "+ cancel_task(task_id)",
        "+ get_or_refresh_device_profile()",
        "- _recent_topic(conv_id): str",
    ], "#f5f3ff", "#7c3aed"))

    svg.append(_class_box(370, 30, 290, "ProviderPluginManager", [
        "- settings: Settings",
        "- store: AuraStore",
        "- credentials: CredentialStore",
    ], [
        "+ list_providers(): list[dict]",
        "+ save_key(id, key, enable)",
        "+ update_provider(id, enabled, role)",
        "+ test_provider(id): dict  // 4-stage",
        "+ get_active_chat_candidates()",
    ], "#fffbeb", "#b45309"))

    svg.append(_class_box(705, 30, 275, "CredentialStore", [
        "- vault_path: Path",
        "- _lock: threading.Lock",
        "- _session_only: dict",
    ], [
        "+ set_key(id, api_key): str",
        "+ get_key(id, env_fallback)",
        "+ delete_key(id): bool",
        "+ status(id): dict  // masked only",
    ], "#fef2f2", "#be123c"))

    svg.append(_class_box(1020, 30, 270, "AuraInterruptManager", [
        "- _frozen: bool",
        "- _autonomy: AutonomyLevel",
        "- _active_task_id: str",
    ], [
        "+ freeze(reason, command)",
        "+ resume(): InterruptState",
        "+ set_autonomy(level)",
        "+ is_turbo(): bool",
    ], "#fffbeb", "#b45309"))

    # Middle: LLMProvider hierarchy
    svg.append(_class_box(370, 295, 290, "&laquo;abstract&raquo; LLMProvider", [
        "+ provider_name: str",
        "+ is_local: bool",
    ], [
        "+ list_models(): list[ModelInfo]",
        "+ health_check(): (bool, int)",
        "+ chat(msgs, model, ...)",
    ], "#eef2ff", "#4f46e5"))

    svg.append(_class_box(30, 515, 225, "OllamaProvider", [
        "+ base_url: str",
        "+ trust_env = False",
    ], [
        "+ health_check()",
        "+ chat(msgs, model)",
    ], "#f0fdfa", "#0d9488"))

    svg.append(_class_box(275, 515, 245, "GeminiProvider", [
        "- _api_key: str  // header",
        "+ default_model: str",
    ], [
        "+ discover_chat_models()",
        "+ chat(msgs, model)",
    ], "#eef2ff", "#4f46e5"))

    svg.append(_class_box(540, 515, 235, "AnthropicProvider", [
        "- _api_key: str",
        "+ default_model: str",
    ], [
        "+ chat(msgs, model)",
    ], "#eef2ff", "#4f46e5"))

    svg.append(_class_box(795, 515, 245, "OpenAICompatibleProvider", [
        "- _api_key: str",
        "+ base_url: str",
    ], [
        "+ chat(msgs, model)",
    ], "#eef2ff", "#4f46e5"))

    # Right & Left supporting classes
    svg.append(_class_box(30, 295, 295, "ReliabilityPipeline", [
        "- store: AuraStore",
        "- gateway: ModelGateway",
    ], [
        "+ verify(VerifyRequest)",
        "  -> VerificationReport",
    ], "#eef2ff", "#4f46e5"))

    svg.append(_class_box(705, 295, 275, "AuraStore (SQLite)", [
        "+ db_path: Path",
        "- _lock: threading.Lock",
    ], [
        "+ save_agent_task(task)",
        "+ save_provider_connection(...)",
        "+ list_conversations(q)",
        "+ save_audit(AuditEntry)",
    ], "#f1f5f9", "#475569"))

    svg.append(_class_box(1020, 295, 270, "&laquo;abstract&raquo; OSAdapter", [
        "+ platform_id: str",
    ], [
        "+ detect_device_profile()",
        "+ get_active_window_title()",
        "+ capture_screen(dir)",
        "+ open_application(key)",
    ], "#f0fdfa", "#0d9488"))

    svg.append(_class_box(1060, 515, 230, "WindowsAdapter", [
        "+ ALLOWLISTED_APPS: dict",
    ], [
        "+ detect_device_profile()",
        "+ open_application(key)",
        "+ find_installed_app(q)",
    ], "#f0fdfa", "#0d9488"))

    # Relations
    svg.append('<line x1="325" y1="100" x2="370" y2="100" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>')
    svg.append('<line x1="660" y1="100" x2="705" y2="100" stroke="#be123c" stroke-width="1.5" marker-end="url(#arrowRed)"/>')
    svg.append('<line x1="178" y1="220" x2="178" y2="295" stroke="#4f46e5" stroke-width="1.5" marker-end="url(#arrowBlue)"/>')
    svg.append('<line x1="515" y1="205" x2="515" y2="295" stroke="#334155" stroke-width="1.5" marker-end="url(#arrow)"/>')
    svg.append('<line x1="660" y1="185" x2="730" y2="295" stroke="#475569" stroke-width="1.5" marker-end="url(#arrow)"/>')
    svg.append('<line x1="1155" y1="205" x2="1155" y2="295" stroke="#0d9488" stroke-width="1.5" marker-end="url(#arrow)"/>')
    # Inheritance lines
    for cx in (142, 398, 658, 918):
        svg.append(f'<polyline points="{cx},515 {cx},478 515,478 515,425" fill="none" stroke="#334155" stroke-width="1.4" marker-end="url(#hollowTriangle)"/>')
    svg.append('<line x1="1175" y1="515" x2="1175" y2="438" stroke="#0d9488" stroke-width="1.4" marker-end="url(#hollowTriangle)"/>')

    # Note at bottom
    svg.append(_box(30, 646, 1260, 60, "#f8fafc", "#cbd5e1", "ModelProviderError (Structured Exception)", ["Attributes: provider, model, category (invalid_credentials | unsupported_model | rate_limited | quota_billing | timeout | network_error | malformed_response), http_status, safe_message, retryable, suggested_resolution"]))
    return _wrap_html("UML Class Diagram", "Core Backend Architecture & Inheritance", "\n".join(svg), W, H, "Fig. 5 — UML Class diagram of AURA's orchestrator, provider plugin system, DPAPI vault, SQLite store, and OSAdapter hierarchy."), W, H


def build_uml_object() -> tuple[str, int, int]:
    W, H = 1320, 580
    svg = []
    # Concrete runtime objects from actual live HP Victus session
    objs = [
        (40, 45, 310, "headAgent : AuraHeadAgent", ["autonomy = GUIDED", "os_adapter = winAdapter", "plugin_manager = pm"]),
        (405, 45, 330, "pm : ProviderPluginManager", ["storage_backend = 'windows_dpapi'", "primary = 'gemini'"]),
        (790, 45, 290, "vault : CredentialStore", ["vault_path = 'data/local/...'", "gemini_key = 'AQ••••kKrw'"]),
        (1105, 45, 185, "ollama : OllamaProvider", ["enabled = False", "model = 'qwen2.5-coder:3b'"]),
        (40, 245, 310, "camTask : AgentTask", ["task_id = 'task_cam_01'", "status = 'PARTIALLY_RESOLVED'", "verified = False", "objective = 'camera_repair'"]),
        (405, 245, 330, "gemini : GeminiProvider", ["selected_model = 'gemini-3.5-flash-lite'", "last_status = 'connected_working'", "latency_ms = 930.4", "header = 'x-goog-api-key'"]),
        (790, 245, 290, "camProbe : CameraDiag", ["device = 'HP Wide Vision HD'", "Problem = 45", "Present = False", "services = 'Running'"]),
        (40, 425, 405, "wifiProbe : WiFiDiag", ["adapter = 'Intel(R) Wi-Fi 6E AX211 160MHz'", "band = '5 GHz · ch 149'", "signal = '75%'", "dns_probe_ms = 144.97"]),
        (495, 425, 395, "deviceProfile : DeviceProfile", ["model = 'HP Victus 15-fa0xxx'", "os = 'Windows 11 Build 26200'", "cpu = 'i5-12450H (8C/12T)'", "ram_gb = 15.68, gpu = 'RTX 3050'"]),
        (940, 425, 350, "approvalCard : ApprovalCard", ["title = 'Open Device Manager & Camera'", "objective_type = 'camera_repair'", "status = 'PARTIALLY_RESOLVED'", "reversible = True"]),
    ]
    for x, y, w, title, lines in objs:
        h = 34 + len(lines) * 18 + 10
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="#334155" stroke-width="1.6"/>')
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="28" rx="6" fill="#eef2ff" stroke="#334155" stroke-width="1.6"/>')
        svg.append(f'<rect x="{x}" y="{y + 22}" width="{w}" height="6" fill="#eef2ff"/>')
        svg.append(f'<line x1="{x}" y1="{y + 28}" x2="{x + w}" y2="{y + 28}" stroke="#334155" stroke-width="1.2"/>')
        svg.append(f'<text x="{x + w / 2}" y="{y + 19}" text-anchor="middle" font-size="11.5" font-weight="700" text-decoration="underline" fill="#0f172a">{title}</text>')
        for i, ln in enumerate(lines):
            svg.append(f'<text x="{x + 10}" y="{y + 48 + i * 18}" font-size="10.2" font-family="Consolas, monospace" fill="#334155">{ln}</text>')

    links = [
        (350, 95, 405, 95, "manages"),
        (735, 95, 790, 95, "decrypts via"),
        (570, 155, 570, 245, "active"),
        (195, 155, 195, 245, "tracks"),
        (350, 305, 405, 305, "uses"),
        (350, 330, 790, 300, "verifies"),
        (195, 360, 240, 425, "reads"),
        (570, 360, 690, 425, "profiles"),
        (350, 355, 940, 465, "owns"),
    ]
    for x1, y1, x2, y2, lbl in links:
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#475569" stroke-width="1.3"/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 4
        svg.append(f'<text x="{mx}" y="{my}" text-anchor="middle" font-size="9.5" fill="#475569">{lbl}</text>')

    return _wrap_html("UML Object Diagram (Live Session Snapshot)", "Measured Runtime State on HP Victus 15-fa0xxx", "\n".join(svg), W, H, "Fig. 6 — UML Object diagram depicting actual observed runtime object instances during the HP Victus camera and Gemini verification session."), W, H


def build_uml_sequence() -> tuple[str, int, int]:
    W, H = 1320, 680
    svg = []
    lifelines = [
        (110, "End User"),
        (315, "React UI"),
        (530, "FastAPI / HeadAgent"),
        (765, "Camera Collector"),
        (995, "WindowsAdapter"),
        (1205, "AuraStore (SQLite)"),
    ]
    for x, name in lifelines:
        svg.append(f'<rect x="{x - 82}" y="20" width="164" height="36" rx="6" fill="#eef2ff" stroke="#4f46e5" stroke-width="1.6"/>')
        svg.append(f'<text x="{x}" y="43" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0f172a">{name}</text>')
        svg.append(f'<line x1="{x}" y1="56" x2="{x}" y2="635" stroke="#94a3b8" stroke-width="1.4" stroke-dasharray="6,4"/>')

    msgs = [
        (96, 110, 315, "1. \"My camera isn't working\"", "#0284c7", False),
        (134, 315, 530, "2. POST /api/v1/agent/message", "#4f46e5", False),
        (172, 530, 765, "3. collect_camera_diagnostics()", "#0d9488", False),
        (210, 765, 530, "4. Problem=45, Present=false, services=Running", "#0d9488", True),
        (248, 530, 1205, "5. save_agent_task(COMPLETED diag)", "#475569", False),
        (286, 530, 315, "6. Error 45 + SolutionComparison", "#4f46e5", True),
        (332, 110, 315, "7. \"Fix without harming my laptop\"", "#0284c7", False),
        (370, 315, 530, "8. POST /agent/message (recent_topic=camera_error_45)", "#4f46e5", False),
        (408, 530, 765, "9. Re-check live PnP before proposing action", "#0d9488", False),
        (446, 530, 315, "10. ApprovalCard (objective_type=camera_repair)", "#b45309", True),
        (490, 110, 315, "11. Clicks Approve & Run", "#0284c7", False),
        (528, 315, 530, "12. POST /agent/tasks/{id}/approve", "#b45309", False),
        (560, 530, 995, "13. open_application(device_manager, camera_settings)", "#0d9488", False),
        (592, 530, 765, "14. MANDATORY post-action verify_camera()", "#be123c", False),
        (622, 530, 315, "15. PARTIALLY_RESOLVED (verified=false: still Error 45)", "#be123c", True),
    ]
    for y, x1, x2, label, col, dashed in msgs:
        dash = ' stroke-dasharray="5,3"' if dashed else ""
        svg.append(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{col}" stroke-width="1.7"{dash} marker-end="url(#arrow)"/>')
        mx = (x1 + x2) / 2
        svg.append(f'<rect x="{mx - 145}" y="{y - 16}" width="290" height="14" rx="2" fill="#ffffff" fill-opacity="0.95"/>')
        svg.append(f'<text x="{mx}" y="{y - 6}" text-anchor="middle" font-size="9.8" font-weight="600" fill="{col}">{label}</text>')

    return _wrap_html("UML Sequence Diagram", "Honest Camera Diagnosis, Approval & Post-Action Verification", "\n".join(svg), W, H, "Fig. 7 — UML Sequence diagram showing that opening Device Manager triggers mandatory post-action re-enumeration rather than falsely claiming success."), W, H


def build_er_schema() -> tuple[str, int, int]:
    W, H = 1320, 660
    svg = []

    def tbl(x: int, y: int, w: int, name: str, cols: list[str], fill: str = "#eef2ff", stroke: str = "#4f46e5") -> str:
        h = 30 + len(cols) * 16 + 10
        out = [
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="{stroke}" stroke-width="1.6"/>',
            f'<rect x="{x}" y="{y}" width="{w}" height="28" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>',
            f'<rect x="{x}" y="{y + 22}" width="{w}" height="6" fill="{fill}"/>',
            f'<line x1="{x}" y1="{y + 28}" x2="{x + w}" y2="{y + 28}" stroke="{stroke}" stroke-width="1.2"/>',
            f'<text x="{x + w / 2}" y="{y + 19}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#0f172a">{name}</text>',
        ]
        for i, c in enumerate(cols):
            out.append(f'<text x="{x + 10}" y="{y + 46 + i * 16}" font-size="10" font-family="Consolas, monospace" fill="#334155">{c}</text>')
        return "\n".join(out)

    svg.append(tbl(30, 30, 265, "conversations", ["PK conversation_id TEXT", "   title TEXT", "   created_at TEXT", "   updated_at TEXT"]))
    svg.append(tbl(345, 30, 290, "conversation_messages", ["PK message_id INTEGER", "FK conversation_id TEXT", "   role TEXT", "   content TEXT", "   meta_json TEXT", "   created_at TEXT"]))
    svg.append(tbl(685, 30, 275, "agent_tasks", ["PK task_id TEXT", "FK conversation_id TEXT", "   objective TEXT", "   status TEXT", "   verified INTEGER", "   task_json TEXT"], "#fef2f2", "#be123c"))
    svg.append(tbl(1005, 30, 285, "provider_connections", ["PK provider_id TEXT", "   enabled INTEGER", "   selected_model TEXT", "   role / base_url TEXT", "   last_status TEXT", "   last_error TEXT"], "#fffbeb", "#b45309"))

    svg.append(tbl(30, 240, 265, "documents", ["PK doc_id TEXT", "   filename TEXT", "   content_type TEXT", "   size_bytes INTEGER", "   page_count INTEGER", "   sha256 TEXT"], "#f0fdfa", "#0d9488"))
    svg.append(tbl(345, 240, 290, "document_chunks", ["PK chunk_id TEXT", "FK doc_id TEXT", "   chunk_index INTEGER", "   page_number INTEGER", "   char_start/end INT", "   text TEXT"], "#f0fdfa", "#0d9488"))
    svg.append(tbl(685, 240, 275, "reports", ["PK report_id TEXT", "   created_at TEXT", "   overall_status TEXT", "   total_claims INTEGER", "   summary_json TEXT", "   report_json TEXT"]))
    svg.append(tbl(1005, 240, 285, "audit_logs", ["PK audit_id TEXT", "   timestamp TEXT", "   permission_level TEXT", "   action / purpose TEXT", "   decision / outcome TEXT", "   details_json TEXT"], "#f1f5f9", "#475569"))

    svg.append(tbl(30, 445, 310, "diagnostic_sessions", ["PK session_id TEXT", "   workflow_type TEXT", "   domain / complaint TEXT", "   status TEXT", "   hypotheses_count INT", "   session_json TEXT"], "#f0fdfa", "#0d9488"))
    svg.append(tbl(405, 445, 310, "device_profile", ["PK profile_id TEXT ('current')", "   profile_json TEXT", "   updated_at TEXT"], "#f0fdfa", "#0d9488"))
    svg.append(tbl(785, 445, 505, "External Vault: credentials.dpapi.json (NOT SQLite)", [
        "Format: JSON map of provider_id -> base64(DPAPI CryptProtectData blob)",
        "Bound to current Windows user account (os-protected)",
        "Never replicated into aura.db, logs, git, or browser localStorage",
    ], "#fef2f2", "#be123c"))

    # Relationships
    svg.append('<line x1="295" y1="88" x2="345" y2="88" stroke="#334155" stroke-width="1.6"/>')
    svg.append('<text x="320" y="80" text-anchor="middle" font-size="10" font-weight="700" fill="#334155">1 : N</text>')
    svg.append('<path d="M 162,150 L 162,190 L 820,190 L 820,150" fill="none" stroke="#be123c" stroke-width="1.4" stroke-dasharray="4,3"/>')
    svg.append('<text x="515" y="184" text-anchor="middle" font-size="10" font-weight="700" fill="#be123c">1 : N (logical link)</text>')
    svg.append('<line x1="295" y1="305" x2="345" y2="305" stroke="#0d9488" stroke-width="1.6"/>')
    svg.append('<text x="320" y="297" text-anchor="middle" font-size="10" font-weight="700" fill="#0d9488">1 : N</text>')
    svg.append('<line x1="1148" y1="186" x2="1148" y2="445" stroke="#be123c" stroke-width="1.4" stroke-dasharray="5,3" marker-end="url(#arrowRed)"/>')
    svg.append('<text x="1158" y="422" font-size="9.5" fill="#be123c">key resolved by provider_id</text>')

    return _wrap_html("Entity-Relationship (ER) Database Schema", "SQLite (aura.db) + Separated DPAPI Vault", "\n".join(svg), W, H, "Fig. 8 — Complete ER schema covering all 10 SQLite tables in aura.db and showing cryptographic separation of API credentials into Windows DPAPI."), W, H


def build_state_machine() -> tuple[str, int, int]:
    W, H = 1320, 420
    svg = []
    states = [
        (30, 140, 150, 56, "#f8fafc", "#475569", "TASK_CREATED", ["Objective logged"]),
        (220, 140, 160, 56, "#eef2ff", "#4f46e5", "INVESTIGATING", ["Read-only probes"]),
        (420, 140, 175, 56, "#fffbeb", "#b45309", "WAITING_APPROVAL", ["ApprovalCard shown"]),
        (635, 140, 145, 56, "#f0f9ff", "#0284c7", "EXECUTING", ["Allowlisted step"]),
        (820, 140, 165, 56, "#f0fdfa", "#0d9488", "ACTION_COMPLETED", ["App / op ran"]),
        (1025, 48, 255, 62, "#ecfdf5", "#059669", "RESOLVED_VERIFIED", ["Objective confirmed on disk/OS"]),
        (1025, 140, 255, 62, "#fffbeb", "#d97706", "PARTIALLY_RESOLVED", ["App opened, Error 45 persists"]),
        (1025, 232, 255, 62, "#fef2f2", "#be123c", "FAILED / BLOCKED", ["Structured error recorded"]),
        (420, 305, 175, 56, "#fef2f2", "#be123c", "CANCELLED", ["User rejected / stopped"]),
        (715, 305, 225, 56, "#1e293b", "#0f172a", "FROZEN (STOP)", ["1.0s countdown • Resume"]),
    ]
    for x, y, w, h, fill, stroke, title, lines in states:
        tc = "#f8fafc" if fill == "#1e293b" else "#0f172a"
        sc = "#cbd5e1" if fill == "#1e293b" else "#334155"
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.9"/>')
        svg.append(f'<text x="{x + w / 2}" y="{y + 24}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{tc}">{title}</text>')
        svg.append(f'<text x="{x + w / 2}" y="{y + 42}" text-anchor="middle" font-size="9.8" fill="{sc}">{lines[0]}</text>')

    arrows = [
        (180, 168, 220, 168, "#334155"),
        (380, 168, 420, 168, "#b45309"),
        (595, 168, 635, 168, "#0284c7"),
        (780, 168, 820, 168, "#0d9488"),
        (985, 152, 1025, 82, "#059669"),
        (985, 168, 1025, 170, "#d97706"),
        (985, 184, 1025, 260, "#be123c"),
        (507, 196, 507, 305, "#be123c"),
        (707, 196, 800, 305, "#0f172a"),
    ]
    for x1, y1, x2, y2, col in arrows:
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="1.8" marker-end="url(#arrow)"/>')

    # Bypass arc for read-only verified checks
    svg.append('<path d="M 300,140 Q 650,15 1025,70" fill="none" stroke="#059669" stroke-width="1.5" stroke-dasharray="5,3" marker-end="url(#arrowTeal)"/>')
    svg.append('<text x="665" y="42" text-anchor="middle" font-size="10" font-weight="600" fill="#059669">Read-only diagnostic / math check (no approval needed)</text>')
    return _wrap_html("Task Lifecycle & Honest Verification State Machine", "Action Execution vs. Objective Resolution", "\n".join(svg), W, H, "Fig. 9 — State transition diagram enforcing honest separation between ACTION_COMPLETED, PARTIALLY_RESOLVED, and RESOLVED_VERIFIED."), W, H


DIAGRAMS = [
    ("system_architecture", build_system_architecture, 1440, 890),
    ("dfd_level0", build_dfd_level0, 1440, 720),
    ("dfd_level1", build_dfd_level1, 1440, 860),
    ("uml_use_case", build_uml_use_case, 1440, 860),
    ("uml_class", build_uml_class, 1440, 900),
    ("uml_object", build_uml_object, 1440, 740),
    ("uml_sequence", build_uml_sequence, 1440, 830),
    ("er_database_schema", build_er_schema, 1440, 820),
    ("verification_state_machine", build_state_machine, 1440, 560),
]


def main() -> None:
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    for name, builder, vw, vh in DIAGRAMS:
        html_str, _, _ = builder()
        html_path = HTML_DIR / f"{name}.html"
        png_path = OUT_DIR / f"{name}.png"
        html_path.write_text(html_str, encoding="utf-8")
        cmd = [
            str(EDGE_EXE),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            f"--user-data-dir={PROFILE_DIR}",
            f"--window-size={vw},{vh}",
            "--force-device-scale-factor=1.5",
            "--hide-scrollbars",
            f"--screenshot={png_path}",
            html_path.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        size = png_path.stat().st_size if png_path.exists() else 0
        print(f"{name:28s} -> exit={res.returncode} size={size:,} bytes")


if __name__ == "__main__":
    main()
