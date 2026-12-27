import { useState } from "react";
import { BarChart3, Loader2, Play } from "lucide-react";
import { api } from "../api";
import type { BenchmarkResult } from "../types";

export function BenchmarksView() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BenchmarkResult | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      setResult(await api.runBenchmark());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Benchmark run failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="aura-heading text-2xl text-[var(--aura-text)]">
            Reliability Evaluation Benchmark
          </h1>
          <p className="mt-1 text-sm text-[var(--aura-muted)]">
            Live execution of <span className="font-mono text-xs">evaluation/datasets/reliability_seed.jsonl</span>{" "}
            (40 manually curated seed cases out of the 500-example target). Zero fabricated metrics.
          </p>
        </div>
        <button
          type="button"
          disabled={loading}
          onClick={() => void run()}
          className="inline-flex items-center gap-2 rounded-lg aura-btn-primary px-4 py-2 text-xs disabled:opacity-60"
        >
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
          Run Seed Benchmark
        </button>
      </header>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-200">
          {error}
        </div>
      )}

      {!result ? (
        <div className="aura-panel border-dashed p-10 text-center">
          <BarChart3 className="mx-auto h-8 w-8 text-[var(--aura-subtle)]" />
          <p className="mt-3 text-sm text-[var(--aura-muted)]">Click &ldquo;Run Seed Benchmark&rdquo; to compute real metrics live.</p>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="aura-panel p-3.5">
              <p className="text-[11px] text-[var(--aura-subtle)]">Dataset Progress</p>
              <p className="mt-1 font-mono text-sm font-semibold text-[var(--p-1)]">{result.dataset_progress}</p>
            </div>
            <div className="aura-panel p-3.5">
              <p className="text-[11px] text-[var(--aura-subtle)]">Exact Match</p>
              <p className="mt-1 font-mono text-lg font-semibold text-emerald-600 dark:text-emerald-300">
                {(result.exact_match_accuracy * 100).toFixed(1)}% ({result.exact_matches}/{result.total_cases})
              </p>
            </div>
            <div className="aura-panel p-3.5">
              <p className="text-[11px] text-[var(--aura-subtle)]">Conflict F1 (P / R)</p>
              <p className="mt-1 font-mono text-sm font-semibold text-[var(--aura-text)]">
                {result.conflict_detection.f1.toFixed(3)} ({result.conflict_detection.precision.toFixed(2)} / {result.conflict_detection.recall.toFixed(2)})
              </p>
            </div>
            <div className="aura-panel p-3.5">
              <p className="text-[11px] text-[var(--aura-subtle)]">FPR / FNR · Time</p>
              <p className="mt-1 font-mono text-sm text-[var(--aura-text)]">
                {result.conflict_detection.false_positive_rate.toFixed(2)} / {result.conflict_detection.false_negative_rate.toFixed(2)} · {result.latency_ms.toFixed(0)} ms
              </p>
            </div>
          </div>

          <div className="aura-panel p-4">
            <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
              Per-Category Breakdown
            </h2>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {Object.entries(result.per_category).map(([cat, stats]) => (
                <div key={cat} className="flex items-center justify-between rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 font-mono text-xs">
                  <span className="text-[var(--aura-text-soft)]">{cat}</span>
                  <span className="text-[var(--p-1)]">
                    {stats.correct}/{stats.total}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <p className="rounded-lg border border-amber-500/25 bg-amber-500/8 px-4 py-2.5 text-xs text-amber-800 dark:text-amber-200">
            {result.disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
