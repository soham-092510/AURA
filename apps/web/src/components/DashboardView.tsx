import { useState } from "react";
import { motion } from "framer-motion";
import {
  ArrowUpRight,
  BarChart3,
  Bug,
  Compass,
  Cpu,
  Gauge,
  MessageSquare,
  Palette,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { DESIGN_STYLES, useTheme, type DesignStyle } from "../theme/ThemeProvider";
import type { HealthResponse, ReportSummary } from "../types";
import { AuraOrb, type OrbState } from "./AuraOrb";
import type { NavTab } from "./Sidebar";
import { OverallStatusPill } from "./VerdictBadge";

interface DashboardViewProps {
  health: HealthResponse | null;
  reports: ReportSummary[];
  diagnostics: Record<string, unknown>[];
  onNavigate: (tab: NavTab) => void;
}

function getGreeting(): string {
  const hr = new Date().getHours();
  if (hr < 12) return "Good morning";
  if (hr < 17) return "Good afternoon";
  return "Good evening";
}

const ORB_STATES: { id: OrbState; label: string }[] = [
  { id: "idle", label: "Idle" },
  { id: "listening", label: "Listening" },
  { id: "thinking", label: "Thinking" },
  { id: "analysing", label: "Analysing" },
  { id: "responding", label: "Responding" },
  { id: "completed", label: "Done" },
];

export function DashboardView({
  health,
  reports,
  diagnostics,
  onNavigate,
}: DashboardViewProps) {
  const { theme, updateTheme } = useTheme();
  const [orbState, setOrbState] = useState<OrbState>("idle");

  const activeCaps = Object.values(health?.capabilities ?? {}).filter(Boolean).length;
  const totalCaps = Object.keys(health?.capabilities ?? {}).length;

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-8">
      {/* Top hero bento row */}
      <section className="grid gap-4 lg:grid-cols-12">
        {/* Main animated intelligence hero card */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="aura-panel relative flex flex-col items-center justify-between gap-6 overflow-hidden p-6 text-center sm:p-8 lg:col-span-8 lg:flex-row lg:text-left"
        >
          <div className="relative z-10 flex-1 space-y-4">
            <div className="inline-flex items-center gap-2 rounded-full border border-[var(--aura-border)] bg-[var(--aura-surface-2)] px-3 py-1 text-xs font-medium text-[var(--aura-muted)]">
              <Sparkles className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
              <span>AURA v{health?.version ?? "0.1.0"} · Local-first Intelligence</span>
            </div>

            <div>
              <h1 className="aura-heading text-3xl leading-tight sm:text-4xl">
                {getGreeting()},{" "}
                <span className="aura-gradient-text">ready to verify?</span>
              </h1>
              <p className="mt-2 max-w-xl text-sm leading-relaxed text-[var(--aura-muted)]">
                Evidence-grounded AI reliability, live Windows Kernel-to-Application diagnostics,
                software &amp; agent auditing, and MACHINA telemetry — all running privately on your
                device.
              </p>
            </div>

            <div className="flex flex-wrap justify-center gap-2.5 lg:justify-start">
              <button
                type="button"
                onClick={() => onNavigate("verify")}
                className="aura-btn-primary inline-flex items-center gap-2 px-4 py-2.5 text-sm"
              >
                <ShieldCheck className="h-4 w-4" />
                Verify an Answer
              </button>
              <button
                type="button"
                onClick={() => onNavigate("diagnostics")}
                className="aura-btn-secondary inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium"
              >
                <Cpu className="h-4 w-4" />
                Diagnose Laptop
              </button>
              <button
                type="button"
                onClick={() => onNavigate("themes")}
                className="aura-btn-secondary inline-flex items-center gap-2 px-3.5 py-2.5 text-sm font-medium"
              >
                <Palette className="h-4 w-4" style={{ color: "var(--p-2)" }} />
                Theme Studio
              </button>
            </div>

            {/* Interactive Orb state preview chips */}
            <div className="pt-1">
              <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--aura-subtle)]">
                Intelligence State
              </p>
              <div className="flex flex-wrap justify-center gap-1.5 lg:justify-start">
                {ORB_STATES.map((s) => {
                  const active = orbState === s.id;
                  return (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => setOrbState(s.id)}
                      className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition-all ${
                        active
                          ? "text-[var(--p-fg)] shadow-sm"
                          : "border border-[var(--aura-border)] bg-[var(--aura-well)] text-[var(--aura-muted)] hover:text-[var(--aura-text)]"
                      }`}
                      style={
                        active
                          ? { background: "linear-gradient(135deg, var(--p-1), var(--p-2))" }
                          : undefined
                      }
                    >
                      {s.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="relative z-10 flex shrink-0 flex-col items-center justify-center">
            <AuraOrb state={orbState} size="lg" />
          </div>
        </motion.div>

        {/* Asymmetric live telemetry stat stack (REAL backend numbers only) */}
        <div className="grid grid-cols-2 gap-4 lg:col-span-4 lg:grid-cols-1">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.06 }}
            className="aura-panel flex flex-col justify-between p-5"
          >
            <div className="flex items-center justify-between text-xs font-medium text-[var(--aura-muted)]">
              <span>Active Capabilities</span>
              <span
                className={`aura-badge px-2 py-0.5 font-mono text-[10px] ${
                  health?.ollama_reachable ? "aura-badge-ok" : "aura-badge-warn"
                }`}
              >
                {health?.ollama_reachable ? "Ollama online" : "Ollama offline"}
              </span>
            </div>
            <div className="mt-3 flex items-baseline gap-2">
              <span className="font-mono text-3xl font-bold text-[var(--aura-text)]">
                {totalCaps ? `${activeCaps}/${totalCaps}` : "—"}
              </span>
              <span className="text-xs text-[var(--aura-subtle)]">live engines</span>
            </div>
            <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-[var(--aura-well)]">
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{
                  width: totalCaps ? `${(activeCaps / totalCaps) * 100}%` : "0%",
                  background: "linear-gradient(90deg, var(--p-1), var(--p-2), var(--p-3))",
                }}
              />
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.12 }}
            className="aura-panel grid grid-cols-3 gap-2 p-4 text-center"
          >
            <div className="aura-well p-2.5">
              <p className="font-mono text-xl font-bold text-[var(--aura-text)]">
                {health?.reports_count ?? 0}
              </p>
              <p className="mt-0.5 text-[10px] uppercase tracking-wider text-[var(--aura-subtle)]">
                Reports
              </p>
            </div>
            <div className="aura-well p-2.5">
              <p className="font-mono text-xl font-bold text-[var(--aura-text)]">
                {health?.documents_count ?? 0}
              </p>
              <p className="mt-0.5 text-[10px] uppercase tracking-wider text-[var(--aura-subtle)]">
                Docs
              </p>
            </div>
            <div className="aura-well p-2.5">
              <p className="font-mono text-xl font-bold text-[var(--aura-text)]">
                {diagnostics.length}
              </p>
              <p className="mt-0.5 text-[10px] uppercase tracking-wider text-[var(--aura-subtle)]">
                Diags
              </p>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Instant Live Style Switcher Bar */}
      <section className="aura-panel flex flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-2 text-xs font-semibold text-[var(--aura-text)]">
          <Palette className="h-4 w-4" style={{ color: "var(--p-1)" }} />
          <span>Try a Design Language:</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {DESIGN_STYLES.map((st) => {
            const active = theme.style === st.id;
            return (
              <button
                key={st.id}
                type="button"
                onClick={() => updateTheme({ style: st.id as DesignStyle })}
                className={`rounded-full px-3 py-1 text-xs font-medium transition-all ${
                  active
                    ? "text-[var(--p-fg)] shadow-sm"
                    : "border border-[var(--aura-border)] bg-[var(--aura-well)] text-[var(--aura-muted)] hover:text-[var(--aura-text)]"
                }`}
                style={
                  active
                    ? { background: "linear-gradient(135deg, var(--p-1), var(--p-2))" }
                    : undefined
                }
              >
                {st.name}
              </button>
            );
          })}
        </div>
      </section>

      {/* Asymmetric colourful Bento quick-launch modules */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-12">
        {[
          {
            tab: "verify" as NavTab,
            title: "AI Verification Engine",
            desc: "Break AI answers into atomic claims, check math & Python syntax, cite real PDFs.",
            icon: ShieldCheck,
            span: "lg:col-span-5",
            tint: "var(--p-1)",
          },
          {
            tab: "diagnostics" as NavTab,
            title: "Windows Device Diagnostics",
            desc: "Read-only camera stack (HP Victus Benchmark 001), GPU thermals, battery, CO₂ & DNS.",
            icon: Cpu,
            span: "lg:col-span-4",
            tint: "var(--p-2)",
          },
          {
            tab: "chat" as NavTab,
            title: "Local Assistant",
            desc: `Private chat via ${health?.default_local_model ?? "Ollama"}.`,
            icon: MessageSquare,
            span: "lg:col-span-3",
            tint: "var(--p-3)",
          },
          {
            tab: "audit" as NavTab,
            title: "Code, Agent & Injection Audit",
            desc: "AST static scan, traceback parser, infinite-loop detector, and prompt-injection check.",
            icon: Bug,
            span: "lg:col-span-4",
            tint: "#f97316",
          },
          {
            tab: "machina" as NavTab,
            title: "MACHINA Telemetry",
            desc: "MAD z-score anomaly detection and linear drift forecasting on sensor CSV/JSON.",
            icon: Gauge,
            span: "lg:col-span-4",
            tint: "#10b981",
          },
          {
            tab: "benchmarks" as NavTab,
            title: "Benchmarks & 32-Domain Ontology",
            desc: "Run the live 40/500 seed reliability eval and inspect all 32 problem domains.",
            icon: BarChart3,
            span: "lg:col-span-4",
            tint: "#8b5cf6",
          },
        ].map((card, i) => {
          const Icon = card.icon;
          return (
            <motion.button
              key={card.tab}
              type="button"
              onClick={() => onNavigate(card.tab)}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: 0.05 * i }}
              className={`aura-panel aura-panel-interactive group flex flex-col justify-between p-5 text-left ${card.span}`}
            >
              <div className="flex items-start justify-between">
                <div
                  className="flex h-11 w-11 items-center justify-center rounded-2xl text-white shadow-md"
                  style={{ background: `linear-gradient(135deg, ${card.tint}, var(--p-2))` }}
                >
                  <Icon className="h-5 w-5" />
                </div>
                <ArrowUpRight className="h-4 w-4 text-[var(--aura-subtle)] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[var(--aura-text)]" />
              </div>
              <div className="mt-5">
                <h2 className="text-base font-semibold text-[var(--aura-text)]">{card.title}</h2>
                <p className="mt-1 text-xs leading-relaxed text-[var(--aura-muted)]">{card.desc}</p>
              </div>
            </motion.button>
          );
        })}
      </section>

      {/* Recent real activity split */}
      <section className="grid min-w-0 gap-4 lg:grid-cols-2">
        <div className="aura-panel min-w-0 overflow-hidden p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--aura-muted)]">
              Recent Verification Reports
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("history")}
              className="text-xs font-medium hover:underline"
              style={{ color: "var(--p-1)" }}
            >
              View all
            </button>
          </div>
          {reports.length === 0 ? (
            <p className="mt-4 text-xs text-[var(--aura-subtle)]">
              No verification reports yet. Run your first audit in Verify.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {reports.slice(0, 4).map((r) => (
                <li
                  key={r.report_id}
                  className="aura-well flex min-w-0 flex-col items-start justify-between gap-2 px-3 py-2.5 text-xs sm:flex-row sm:items-center sm:gap-3"
                >
                  <div className="w-full min-w-0 flex-1">
                    <p className="truncate font-medium text-[var(--aura-text)]">{r.answer_preview}</p>
                    <p className="mt-0.5 truncate font-mono text-[10px] text-[var(--aura-subtle)]">
                      {r.report_id} · {r.total_claims} claims · {r.latency_ms.toFixed(0)} ms
                    </p>
                  </div>
                  <div className="shrink-0">
                    <OverallStatusPill status={r.overall_status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="aura-panel min-w-0 overflow-hidden p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--aura-muted)]">
              Recent Diagnostic Sessions
            </h2>
            <button
              type="button"
              onClick={() => onNavigate("taxonomy")}
              className="inline-flex items-center gap-1 text-xs font-medium hover:underline"
              style={{ color: "var(--p-1)" }}
            >
              <Compass className="h-3.5 w-3.5" />
              32 Domains
            </button>
          </div>
          {diagnostics.length === 0 ? (
            <p className="mt-4 text-xs text-[var(--aura-subtle)]">
              No diagnostic sessions recorded yet. Run a camera, health, or network probe.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {diagnostics.slice(0, 4).map((d) => (
                <li
                  key={String(d.session_id)}
                  className="aura-well flex min-w-0 flex-col items-start justify-between gap-2 px-3 py-2.5 text-xs sm:flex-row sm:items-center sm:gap-3"
                >
                  <div className="w-full min-w-0 flex-1">
                    <p className="truncate font-medium text-[var(--aura-text)]">{String(d.complaint)}</p>
                    <p className="mt-0.5 truncate font-mono text-[10px] text-[var(--aura-subtle)]">
                      {String(d.workflow_type)} · {String(d.hypotheses_count)} hypotheses
                    </p>
                  </div>
                  <span className="aura-badge aura-badge-info shrink-0 px-2 py-0.5 font-mono text-[10px]">
                    {String(d.status)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </div>
  );
}
