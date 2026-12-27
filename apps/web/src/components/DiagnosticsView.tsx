import { useState } from "react";
import {
  Activity,
  AlertTriangle,
  Camera,
  CheckCircle2,
  Loader2,
  Play,
  RotateCcw,
  ShieldAlert,
  Wifi,
  XCircle,
} from "lucide-react";
import { api } from "../api";
import type { DiagnosticSession } from "../types";

const RISK_STYLE: Record<string, string> = {
  LOW_RISK: "border-emerald-500/30 bg-emerald-500/12 text-emerald-600 dark:text-emerald-300",
  MODERATE_RISK: "border-amber-500/30 bg-amber-500/12 text-amber-700 dark:text-amber-300",
  HIGH_RISK: "border-rose-500/30 bg-rose-500/12 text-rose-600 dark:text-rose-300",
  UNKNOWN: "border-slate-500/30 bg-slate-500/15 text-[var(--aura-muted)]",
};

export function DiagnosticsView({ onUpdated }: { onUpdated: () => void }) {
  const [complaint, setComplaint] = useState("");
  const [dnsTarget, setDnsTarget] = useState("example.com");
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [session, setSession] = useState<DiagnosticSession | null>(null);

  const run = async (workflow: string, customComplaint?: string) => {
    setLoading(workflow);
    setError(null);
    try {
      const res = await api.startDiagnostic({
        workflow_type: workflow,
        complaint: customComplaint ?? (complaint.trim() || `Run ${workflow} read-only diagnostic`),
        payload: workflow === "network" ? { dns_target: dnsTarget } : {},
      });
      setSession(res);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Diagnostic run failed.");
    } finally {
      setLoading(null);
    }
  };

  const act = async (fn: () => Promise<DiagnosticSession>, key: string) => {
    setLoading(key);
    setError(null);
    try {
      const updated = await fn();
      setSession(updated);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setLoading(null);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header>
        <h1 className="aura-heading text-2xl text-[var(--aura-text)]">
          Windows Kernel-to-Application Diagnostics
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-[var(--aura-muted)]">
          Strictly read-only P2 inspection across hardware, PnP enumeration, signed drivers,
          services, privacy registry, Event Logs, GPU thermals/energy, and network DNS. Any
          proposed change requires consequence review and explicit approval.
        </p>
      </header>

      {/* Quick probes */}
      <section className="grid gap-3 md:grid-cols-3">
        <button
          type="button"
          disabled={loading !== null}
          onClick={() => void run("camera", "HP Victus Benchmark 001: camera preview/settings diagnostic")}
          className="flex flex-col items-start gap-2 aura-panel p-4 text-left transition-colors hover:border-[var(--p-1)] disabled:opacity-60"
        >
          <div className="flex w-full items-center justify-between">
            <Camera className="h-5 w-5 text-[var(--p-1)]" />
            {loading === "camera" && <Loader2 className="h-4 w-4 animate-spin text-[var(--p-1)]" />}
          </div>
          <p className="text-sm font-semibold text-[var(--aura-text)]">Camera Stack (Benchmark 001)</p>
          <p className="text-xs text-[var(--aura-muted)]">
            PnP devices, drivers, FrameServer/camsvc, privacy consent, and Event Logs.
          </p>
        </button>

        <button
          type="button"
          disabled={loading !== null}
          onClick={() => void run("performance", "System health, CPU/RAM/GPU thermal, energy and carbon estimate")}
          className="flex flex-col items-start gap-2 aura-panel p-4 text-left transition-colors hover:border-[var(--p-1)] disabled:opacity-60"
        >
          <div className="flex w-full items-center justify-between">
            <Activity className="h-5 w-5 text-emerald-400" />
            {loading === "performance" && <Loader2 className="h-4 w-4 animate-spin text-emerald-400" />}
          </div>
          <p className="text-sm font-semibold text-[var(--aura-text)]">System Health &amp; Energy</p>
          <p className="text-xs text-[var(--aura-muted)]">
            CPU, RAM pressure, top processes, disks, battery, RTX GPU watts/temp, CO₂ estimate.
          </p>
        </button>

        <div className="flex flex-col justify-between gap-2 aura-panel p-4">
          <div className="flex items-center justify-between">
            <Wifi className="h-5 w-5 text-amber-400" />
            {loading === "network" && <Loader2 className="h-4 w-4 animate-spin text-amber-400" />}
          </div>
          <div>
            <p className="text-sm font-semibold text-[var(--aura-text)]">Network &amp; DNS Probe</p>
            <div className="mt-2 flex gap-2">
              <input
                type="text"
                value={dnsTarget}
                onChange={(e) => setDnsTarget(e.target.value)}
                aria-label="DNS hostname to probe"
                className="min-w-0 flex-1 rounded-md border border-[var(--aura-border-strong)] bg-[var(--aura-well)] px-2.5 py-1 font-mono text-xs text-[var(--aura-text)]"
              />
              <button
                type="button"
                disabled={loading !== null}
                onClick={() => void run("network", `Check network adapters and DNS for ${dnsTarget}`)}
                className="rounded-md aura-btn-primary px-3 py-1 text-xs disabled:opacity-60"
              >
                Run
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Auto-route complaint */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (complaint.trim()) void run("auto", complaint.trim());
        }}
        className="flex flex-col gap-2 aura-panel p-3 sm:flex-row"
      >
        <input
          type="text"
          value={complaint}
          onChange={(e) => setComplaint(e.target.value)}
          placeholder="Describe a problem in plain English (e.g., 'My HP Victus camera is not working' or 'My laptop is overheating')…"
          className="flex-1 rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 text-sm text-[var(--aura-text)] placeholder:text-[var(--aura-subtle)]"
        />
        <button
          type="submit"
          disabled={loading !== null || !complaint.trim()}
          className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-[var(--p-1)] bg-[var(--p-soft)] px-4 py-2 text-xs font-semibold text-[var(--p-1)] hover:bg-sky-500/25 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          Auto-Diagnose
        </button>
      </form>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-200">
          {error}
        </div>
      )}

      {session && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 aura-panel p-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs text-[var(--p-1)]">{session.session_id}</span>
                <span className="rounded-full border border-[var(--aura-border-strong)] px-2.5 py-0.5 text-xs text-[var(--aura-text)]">
                  {session.domain}
                </span>
                <span className="rounded-full border border-[var(--p-1)] bg-[var(--p-soft)] px-2.5 py-0.5 font-mono text-[11px] text-[var(--p-1)]">
                  {session.status}
                </span>
              </div>
              <p className="mt-1 text-xs text-[var(--aura-muted)]">{session.honesty_note}</p>
            </div>
            <span className="font-mono text-xs text-[var(--aura-subtle)]">
              {session.latency_ms.toFixed(0)} ms
            </span>
          </div>

          {/* Hypotheses */}
          <section className="space-y-2.5">
            <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
              Ranked Root-Cause Hypotheses ({session.hypotheses.length})
            </h2>
            <div className="grid gap-3 md:grid-cols-2">
              {session.hypotheses.map((h) => (
                <article key={h.hypothesis_id} className="aura-panel p-4 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-[var(--p-1)]">{h.hypothesis_id}</span>
                    <span className="font-mono text-[var(--aura-muted)]">
                      {h.category} · {(h.confidence * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm font-medium text-[var(--aura-text)]">{h.title}</p>
                  <ul className="mt-2 space-y-1 text-[var(--aura-text-soft)]">
                    {h.supporting_evidence.map((e, i) => (
                      <li key={i} className="font-mono text-[11px] text-[var(--aura-muted)]">
                        • {e}
                      </li>
                    ))}
                  </ul>
                  <p className="mt-2.5 border-t border-[var(--aura-border)] pt-2 text-[var(--aura-muted)]">
                    <span className="font-semibold text-[var(--aura-text)]">Next check:</span> {h.next_check}
                  </p>
                </article>
              ))}
            </div>
          </section>

          {/* Action plans & Pre-Repair Consequence Engine */}
          {session.action_plans.length > 0 && (
            <section className="space-y-2.5">
              <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
                Proposed Actions &amp; Pre-Repair Consequence Predictions
              </h2>
              <div className="space-y-3">
                {session.action_plans.map((actItem) => {
                  const c = actItem.consequence;
                  return (
                    <article key={actItem.action_id} className="aura-panel p-4 text-xs">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[10px] font-medium ${RISK_STYLE[c.risk_level] ?? RISK_STYLE.UNKNOWN}`}>
                              {c.risk_level === "HIGH_RISK" ? <ShieldAlert className="h-3 w-3" /> : <AlertTriangle className="h-3 w-3" />}
                              {c.risk_level}
                            </span>
                            <span className="font-mono text-[11px] text-[var(--aura-subtle)]">
                              {c.permission_level} · {actItem.approval_status}
                            </span>
                          </div>
                          <h3 className="mt-1.5 text-sm font-semibold text-[var(--aura-text)]">{actItem.title}</h3>
                          <p className="mt-1 text-[var(--aura-text-soft)]">{c.user_explanation}</p>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={loading !== null}
                            onClick={() => void act(() => api.approveAction(session.session_id, actItem.action_id, true), actItem.action_id)}
                            className="inline-flex items-center gap-1 rounded-md border border-emerald-500/40 bg-emerald-500/12 px-2.5 py-1.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-200 hover:bg-emerald-500/20 disabled:opacity-50"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Approve
                          </button>
                          <button
                            type="button"
                            disabled={loading !== null}
                            onClick={() => void act(() => api.approveAction(session.session_id, actItem.action_id, false), actItem.action_id)}
                            className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 bg-rose-500/12 px-2.5 py-1.5 text-[11px] font-medium text-rose-700 dark:text-rose-200 hover:bg-rose-500/20 disabled:opacity-50"
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Reject
                          </button>
                          <button
                            type="button"
                            disabled={loading !== null}
                            onClick={() => void act(() => api.executeAction(session.session_id, actItem.action_id, true), actItem.action_id)}
                            className="rounded-md border border-[var(--aura-border-strong)] bg-[var(--aura-well)] px-2.5 py-1.5 text-[11px] text-[var(--aura-text)] hover:border-[var(--p-1)]"
                          >
                            Dry-Run
                          </button>
                          <button
                            type="button"
                            disabled={loading !== null || actItem.approval_status !== "APPROVED"}
                            onClick={() => void act(() => api.executeAction(session.session_id, actItem.action_id, false), actItem.action_id)}
                            className="rounded-md aura-btn-primary px-2.5 py-1.5 text-[11px] disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            Execute
                          </button>
                          {actItem.approval_status === "EXECUTED" && (
                            <button
                              type="button"
                              disabled={loading !== null}
                              onClick={() => void act(() => api.rollbackAction(session.session_id, actItem.action_id), actItem.action_id)}
                              className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 px-2.5 py-1.5 text-[11px] text-amber-800 dark:text-amber-200"
                            >
                              <RotateCcw className="h-3 w-3" />
                              Record Rollback
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="mt-3 grid gap-2 border-t border-[var(--aura-border)] pt-3 sm:grid-cols-2">
                        <div>
                          <span className="text-[10px] uppercase tracking-wider text-[var(--aura-subtle)]">Outcome Summary</span>
                          <p className="mt-0.5 text-[var(--aura-text)]">{c.outcome_summary}</p>
                        </div>
                        <div>
                          <span className="text-[10px] uppercase tracking-wider text-[var(--aura-subtle)]">Rollback Strategy</span>
                          <p className="mt-0.5 text-[var(--aura-muted)]">{c.rollback_strategy}</p>
                        </div>
                      </div>

                      {actItem.execution_result && (
                        <pre className="mt-3 overflow-x-auto rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-2.5 font-mono text-[11px] text-[var(--p-1)]">
                          {JSON.stringify(actItem.execution_result, null, 2)}
                        </pre>
                      )}
                    </article>
                  );
                })}
              </div>
            </section>
          )}

          {/* Action timeline & raw evidence */}
          <div className="grid gap-4 lg:grid-cols-2">
            <section className="aura-panel p-4">
              <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
                Action Timeline ({session.timeline.length})
              </h2>
              <ol className="mt-3 space-y-2 text-xs">
                {session.timeline.map((ev, i) => (
                  <li key={i} className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2">
                    <div className="flex items-center justify-between font-mono text-[10px] text-[var(--p-1)]">
                      <span>{ev.stage}</span>
                      <span className="text-[var(--aura-subtle)]">{new Date(ev.timestamp).toLocaleTimeString()}</span>
                    </div>
                    <p className="mt-1 text-[var(--aura-text)]">{ev.summary}</p>
                  </li>
                ))}
              </ol>
            </section>

            <section className="aura-panel p-4">
              <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
                Collected Read-Only Evidence (Raw JSON)
              </h2>
              <pre className="mt-3 max-h-72 overflow-auto rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-3 font-mono text-[11px] leading-relaxed text-[var(--aura-text-soft)]">
                {JSON.stringify(session.evidence, null, 2)}
              </pre>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
