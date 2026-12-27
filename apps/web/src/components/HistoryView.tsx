import { useState } from "react";
import { AlertCircle, ChevronRight, History, Loader2 } from "lucide-react";
import { api } from "../api";
import type { ReportSummary, VerificationReport } from "../types";
import { OverallStatusPill, VerdictBadge } from "./VerdictBadge";

interface HistoryViewProps {
  reports: ReportSummary[];
}

export function HistoryView({ reports }: HistoryViewProps) {
  const [selected, setSelected] = useState<VerificationReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const openReport = async (reportId: string) => {
    setLoading(true);
    setError(null);
    try {
      const full = await api.getReport(reportId);
      setSelected(full);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load report.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header>
        <h1 className="aura-heading text-2xl text-[var(--aura-text)]">Verification Reports</h1>
        <p className="mt-1 text-sm text-[var(--aura-muted)]">
          Persisted history of every verification audit stored in local SQLite.
        </p>
      </header>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {reports.length === 0 ? (
        <div className="aura-panel border-dashed p-10 text-center">
          <History className="mx-auto h-8 w-8 text-[var(--aura-subtle)]" />
          <p className="mt-3 text-sm font-medium text-[var(--aura-text)]">No reports recorded yet</p>
          <p className="mt-1 text-xs text-[var(--aura-subtle)]">
            Run a verification in the Verify view to generate and store an audit report.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-5">
          <div className="space-y-2 lg:col-span-2">
            {reports.map((r) => {
              const isActive = selected?.report_id === r.report_id;
              return (
                <button
                  key={r.report_id}
                  type="button"
                  onClick={() => void openReport(r.report_id)}
                  className={`flex w-full items-start justify-between gap-2 rounded-xl border p-3.5 text-left transition-colors ${
                    isActive
                      ? "border-[var(--p-1)] bg-[var(--p-soft)]"
                      : "border-[var(--aura-border)] bg-[var(--aura-surface)] hover:border-[var(--aura-border-strong)]"
                  }`}
                >
                  <div className="min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <OverallStatusPill status={r.overall_status} />
                      <span className="font-mono text-[11px] text-[var(--aura-subtle)]">
                        {r.total_claims} claims
                      </span>
                    </div>
                    <p className="line-clamp-2 text-xs text-[var(--aura-text)]">{r.answer_preview}</p>
                    <p className="font-mono text-[10px] text-[var(--aura-subtle)]">
                      {r.report_id} · {new Date(r.created_at).toLocaleString()}
                    </p>
                  </div>
                  <ChevronRight className="mt-1 h-4 w-4 shrink-0 text-[var(--aura-subtle)]" />
                </button>
              );
            })}
          </div>

          <div className="aura-panel p-4 lg:col-span-3">
            {loading ? (
              <div className="flex items-center gap-2 text-sm text-[var(--aura-muted)]">
                <Loader2 className="h-4 w-4 animate-spin text-[var(--p-1)]" />
                Loading report…
              </div>
            ) : !selected ? (
              <p className="text-sm text-[var(--aura-subtle)]">
                Select a report from the list to inspect its claim verdicts and provenance.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--aura-border)] pb-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <OverallStatusPill status={selected.overall_status} />
                    <span className="font-mono text-xs text-[var(--aura-muted)]">{selected.report_id}</span>
                  </div>
                  <span className="font-mono text-xs text-[var(--aura-subtle)]">
                    {selected.latency_ms.toFixed(0)} ms
                  </span>
                </div>

                <div className="space-y-2">
                  {selected.claims.map((c) => (
                    <div
                      key={c.claim.claim_id}
                      className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-3 text-xs"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-semibold text-[var(--p-1)]">
                          {c.claim.claim_id}
                        </span>
                        <VerdictBadge status={c.status} />
                        <span className="font-mono text-[var(--aura-subtle)]">{c.method}</span>
                      </div>
                      <p className="mt-1.5 text-sm text-[var(--aura-text)]">{c.claim.text}</p>
                      <p className="mt-1 text-[var(--aura-muted)]">{c.rationale}</p>
                    </div>
                  ))}
                </div>

                <div>
                  <h3 className="text-[11px] font-medium uppercase tracking-wider text-[var(--aura-subtle)]">
                    Revised Answer
                  </h3>
                  <pre className="mt-1.5 whitespace-pre-wrap rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-3 font-sans text-xs leading-relaxed text-[var(--aura-text)]">
                    {selected.revised_answer}
                  </pre>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
