import { CheckCircle2, CloudOff, Lock, MinusCircle, RefreshCw } from "lucide-react";
import type { AuditEntry, HealthResponse, ModelInfo, PrivacySettings } from "../types";

interface SettingsViewProps {
  health: HealthResponse | null;
  models: ModelInfo[];
  privacy: PrivacySettings | null;
  auditEntries: AuditEntry[];
  onRefresh: () => Promise<void>;
}

const CAP_LABELS: Record<string, string> = {
  chat: "Local conversation (ModelGateway)",
  claim_extraction: "Atomic claim extraction (LLM + deterministic fallback)",
  deterministic_math_check: "Safe AST math verification",
  deterministic_python_syntax_check: "Static Python syntax check (ast.parse)",
  document_ingestion_txt_md_pdf: "Document ingestion (.txt / .md / .pdf)",
  conversation_conflict_check: "Conversation context conflict detection",
  mcp_stdio_server: "MCP Companion stdio server (8 tools, JSON-RPC 2.0)",
  universal_taxonomy_32_domains: "Universal taxonomy (32 domains, 17 root causes)",
  windows_camera_readonly_diag: "Windows Camera read-only stack (Benchmark 001)",
  windows_health_thermal_energy: "Windows CPU/RAM/GPU thermal, energy & CO₂ estimate",
  windows_network_readonly_diag: "Windows network adapter & DNS probe",
  software_static_and_traceback: "Python AST static & traceback analyzer",
  agent_trace_auditor: "Agentic AI execution-trace auditor",
  prompt_injection_scanner: "Heuristic prompt-injection scanner",
  machina_telemetry_csv_json: "MACHINA time-series anomaly & drift analyzer",
  reliability_seed_benchmark_40: "Runnable reliability seed benchmark (40 / 500)",
  live_web_search: "Live web search (not enabled)",
  auto_kernel_driver_install: "Automated kernel driver install (blocked for safety)",
  voice_and_screen_recording: "Voice & screen recording (Milestone 10)",
  live_industrial_plc_control: "Live industrial PLC/machine control (unvalidated)",
};

export function SettingsView({
  health,
  models,
  privacy,
  auditEntries,
  onRefresh,
}: SettingsViewProps) {
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="aura-heading text-2xl text-[var(--aura-text)]">
            Models, Privacy &amp; Capabilities
          </h1>
          <p className="mt-1 text-sm text-[var(--aura-muted)]">
            Live runtime status directly from <span className="font-mono text-xs">/api/v1/health</span>,{" "}
            <span className="font-mono text-xs">/models</span>,{" "}
            <span className="font-mono text-xs">/privacy</span>, and{" "}
            <span className="font-mono text-xs">/audit</span>.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void onRefresh()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--aura-border-strong)] bg-[var(--aura-surface)] px-3 py-1.5 text-xs font-medium text-[var(--aura-text)] hover:border-[var(--p-1)] hover:text-[var(--aura-text)]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh status
        </button>
      </header>

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Privacy policy */}
        <section className="aura-panel p-4">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
            {privacy?.local_only ? (
              <Lock className="h-3.5 w-3.5 text-emerald-400" />
            ) : (
              <CloudOff className="h-3.5 w-3.5 text-amber-400" />
            )}
            Privacy &amp; Routing Policy
          </div>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--aura-text-soft)]">
            {privacy?.note ?? "Loading policy…"}
          </p>
          <dl className="mt-4 grid grid-cols-2 gap-2.5 text-xs">
            <div className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-2.5">
              <dt className="text-[var(--aura-subtle)]">Cloud allowed</dt>
              <dd className="mt-0.5 font-mono text-[var(--aura-text)]">
                {privacy ? (privacy.allow_cloud_models ? "true" : "false") : "—"}
              </dd>
            </div>
            <div className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-2.5">
              <dt className="text-[var(--aura-subtle)]">Cloud key configured</dt>
              <dd className="mt-0.5 font-mono text-[var(--aura-text)]">
                {privacy ? (privacy.cloud_configured ? "true" : "false") : "—"}
              </dd>
            </div>
            <div className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-2.5">
              <dt className="text-[var(--aura-subtle)]">Default local model</dt>
              <dd className="mt-0.5 truncate font-mono text-[var(--p-1)]">
                {privacy?.default_local_model ?? "—"}
              </dd>
            </div>
            <div className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-2.5">
              <dt className="text-[var(--aura-subtle)]">Require consent</dt>
              <dd className="mt-0.5 font-mono text-[var(--aura-text)]">
                {privacy ? (privacy.require_cloud_consent ? "true" : "false") : "—"}
              </dd>
            </div>
          </dl>
        </section>

        {/* Honest Capability Matrix */}
        <section className="aura-panel p-4">
          <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
            v0.1 Capability Matrix (Honest Status)
          </h2>
          <ul className="mt-3 space-y-2 text-xs">
            {Object.entries(health?.capabilities ?? {}).map(([key, enabled]) => (
              <li
                key={key}
                className="flex items-center justify-between gap-2 rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2"
              >
                <span className="text-[var(--aura-text-soft)]">{CAP_LABELS[key] ?? key}</span>
                {enabled ? (
                  <span className="inline-flex items-center gap-1 font-mono text-[11px] text-emerald-600 dark:text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Active
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[var(--aura-subtle)]">
                    <MinusCircle className="h-3.5 w-3.5" />
                    Planned
                  </span>
                )}
              </li>
            ))}
          </ul>
        </section>
      </div>

      {/* Model inventory */}
      <section className="aura-panel p-4">
        <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
          Configured &amp; Detected Models
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[540px] text-left text-xs">
            <thead className="border-b border-[var(--aura-border)] text-[11px] uppercase text-[var(--aura-subtle)]">
              <tr>
                <th className="py-2 pr-4 font-medium">Model</th>
                <th className="py-2 pr-4 font-medium">Provider</th>
                <th className="py-2 pr-4 font-medium">Location</th>
                <th className="py-2 pr-4 font-medium">Status</th>
                <th className="py-2 font-medium">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--aura-border)]">
              {models.map((m) => (
                <tr key={`${m.provider}-${m.name}`}>
                  <td className="py-2.5 pr-4 font-mono text-[var(--aura-text)]">{m.name}</td>
                  <td className="py-2.5 pr-4 font-mono text-[var(--aura-muted)]">{m.provider}</td>
                  <td className="py-2.5 pr-4 text-[var(--aura-text-soft)]">{m.is_local ? "Local" : "Cloud"}</td>
                  <td className="py-2.5 pr-4">
                    <span
                      className={`font-mono ${m.available ? "text-emerald-600 dark:text-emerald-300" : "text-[var(--aura-subtle)]"}`}
                    >
                      {m.available ? "Available" : "Unavailable"}
                    </span>
                  </td>
                  <td className="py-2.5 text-[var(--aura-muted)]">{m.notes ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Audit log */}
      <section className="aura-panel p-4">
        <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
          Recent Audit Log ({auditEntries.length})
        </h2>
        {auditEntries.length === 0 ? (
          <p className="mt-2 text-xs text-[var(--aura-subtle)]">No audit events recorded yet.</p>
        ) : (
          <div className="mt-3 max-h-64 overflow-auto">
            <table className="w-full min-w-[600px] text-left text-xs">
              <thead className="border-b border-[var(--aura-border)] text-[11px] uppercase text-[var(--aura-subtle)]">
                <tr>
                  <th className="py-2 pr-3 font-medium">Time</th>
                  <th className="py-2 pr-3 font-medium">Perm</th>
                  <th className="py-2 pr-3 font-medium">Action</th>
                  <th className="py-2 pr-3 font-medium">Decision</th>
                  <th className="py-2 font-medium">Outcome</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--aura-border)] font-mono text-[11px]">
                {auditEntries.map((entry) => (
                  <tr key={entry.audit_id}>
                    <td className="py-2 pr-3 text-[var(--aura-subtle)]">
                      {new Date(entry.timestamp).toLocaleTimeString()}
                    </td>
                    <td className="py-2 pr-3 text-[var(--p-1)]">{entry.permission_level}</td>
                    <td className="py-2 pr-3 text-[var(--aura-text)]">{entry.action}</td>
                    <td className="py-2 pr-3 text-[var(--aura-text-soft)]">{entry.decision}</td>
                    <td className="py-2 text-[var(--aura-muted)]">{entry.outcome}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
