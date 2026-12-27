import { useState } from "react";
import { Gauge, Loader2 } from "lucide-react";
import { api } from "../api";
import type { DiagnosticSession } from "../types";

const SAMPLE_VALUES = "2.1, 2.2, 2.0, 2.3, 2.1, 2.4, 2.5, 2.6, 2.7, 2.9, 3.1, 3.2, 3.4, 3.8, 5.9, 3.7, 4.1, 4.3, 4.8";

interface MachinaEvidence {
  status?: string;
  sample_count?: number;
  anomaly_count?: number;
  warning_threshold?: number | null;
  baseline?: {
    mean: number;
    median: number;
    stdev: number;
    slope_per_sample: number;
    total_change_pct: number;
  };
  anomalies?: { index: number; value: number; robust_z: number; reason: string }[];
  series?: { index: number; label: string; value: number }[];
  crossing_estimate?: string | null;
  uncertainty_note?: string;
}

export function MachinaView() {
  const [machine, setMachine] = useState("Cooling Motor A (sample CSV)");
  const [metric, setMetric] = useState("vibration");
  const [unit, setUnit] = useState("mm/s");
  const [threshold, setThreshold] = useState("4.5");
  const [rawValues, setRawValues] = useState(SAMPLE_VALUES);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<MachinaEvidence | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const values = rawValues
        .split(/[,\s\n]+/)
        .map((s) => Number(s.trim()))
        .filter((n) => Number.isFinite(n));
      if (values.length < 5) {
        throw new Error("Enter at least 5 numeric readings.");
      }
      const res: DiagnosticSession = await api.analyzeMachina({
        machine_name: machine,
        metric_name: metric,
        unit,
        values,
        warning_threshold: threshold.trim() ? Number(threshold) : undefined,
      });
      setResult(res.evidence as unknown as MachinaEvidence);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Telemetry analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  const series = result?.series ?? [];
  const anomalyIdx = new Set((result?.anomalies ?? []).map((a) => a.index));
  const w = 680;
  const h = 210;
  const pad = 24;
  const vals = series.map((s) => s.value);
  const threshNum = result?.warning_threshold ?? null;
  const minV = vals.length ? Math.min(...vals, threshNum ?? vals[0]) * 0.92 : 0;
  const maxV = vals.length ? Math.max(...vals, threshNum ?? vals[0]) * 1.08 : 1;
  const span = Math.max(maxV - minV, 1e-6);
  const px = (i: number) => pad + (i / Math.max(series.length - 1, 1)) * (w - pad * 2);
  const py = (v: number) => h - pad - ((v - minV) / span) * (h - pad * 2);
  const polyline = series.map((s, i) => `${px(i).toFixed(1)},${py(s.value).toFixed(1)}`).join(" ");

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header>
        <h1 className="aura-heading text-2xl text-[var(--aura-text)]">
          MACHINA — Sensor Telemetry &amp; Drift Analyzer
        </h1>
        <p className="mt-1 text-sm text-[var(--aura-muted)]">
          Statistical MAD z-score anomaly detection and linear drift analysis on user-supplied
          sensor data. No live industrial PLC connection is claimed.
        </p>
      </header>

      <section className="grid gap-4 aura-panel p-4 lg:grid-cols-4">
        <input value={machine} onChange={(e) => setMachine(e.target.value)} placeholder="Machine name" className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 text-xs text-[var(--aura-text)]" />
        <input value={metric} onChange={(e) => setMetric(e.target.value)} placeholder="Metric (e.g., vibration)" className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 text-xs text-[var(--aura-text)]" />
        <input value={unit} onChange={(e) => setUnit(e.target.value)} placeholder="Unit" className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 font-mono text-xs text-[var(--aura-text)]" />
        <input value={threshold} onChange={(e) => setThreshold(e.target.value)} placeholder="Warning threshold" className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 font-mono text-xs text-[var(--aura-text)]" />
        <div className="lg:col-span-4">
          <label className="block text-[11px] font-medium uppercase tracking-wider text-[var(--aura-subtle)]">
            Time-Series Readings (comma or newline separated)
          </label>
          <textarea
            value={rawValues}
            onChange={(e) => setRawValues(e.target.value)}
            rows={3}
            className="mt-1 w-full rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-3 font-mono text-xs text-[var(--aura-text)]"
          />
        </div>
        <div className="lg:col-span-4">
          <button
            type="button"
            disabled={loading}
            onClick={() => void run()}
            className="inline-flex items-center gap-2 rounded-lg aura-btn-primary px-4 py-2 text-xs"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Gauge className="h-3.5 w-3.5" />}
            Analyze Telemetry
          </button>
        </div>
      </section>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-200">
          {error}
        </div>
      )}

      {result && (
        <section className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="aura-panel p-3">
              <p className="text-[11px] text-[var(--aura-subtle)]">Status</p>
              <p className="mt-1 font-mono text-sm font-semibold text-[var(--p-1)]">{result.status}</p>
            </div>
            <div className="aura-panel p-3">
              <p className="text-[11px] text-[var(--aura-subtle)]">Anomalies</p>
              <p className="mt-1 font-mono text-sm font-semibold text-rose-600 dark:text-rose-300">{result.anomaly_count ?? 0}</p>
            </div>
            <div className="aura-panel p-3">
              <p className="text-[11px] text-[var(--aura-subtle)]">Slope / sample</p>
              <p className="mt-1 font-mono text-sm text-[var(--aura-text)]">{result.baseline?.slope_per_sample ?? "—"}</p>
            </div>
            <div className="aura-panel p-3">
              <p className="text-[11px] text-[var(--aura-subtle)]">Total Drift</p>
              <p className="mt-1 font-mono text-sm text-[var(--aura-text)]">{result.baseline?.total_change_pct ?? 0}%</p>
            </div>
          </div>

          <div className="overflow-x-auto aura-panel p-4">
            <svg viewBox={`0 0 ${w} ${h}`} className="h-52 w-full min-w-[460px]">
              {threshNum !== null && (
                <line
                  x1={pad}
                  y1={py(threshNum)}
                  x2={w - pad}
                  y2={py(threshNum)}
                  stroke="#FB7185"
                  strokeDasharray="5 5"
                  strokeWidth="1.5"
                />
              )}
              <polyline fill="none" stroke="#38BDF8" strokeWidth="2" points={polyline} />
              {series.map((s, i) => (
                <circle
                  key={s.index}
                  cx={px(i)}
                  cy={py(s.value)}
                  r={anomalyIdx.has(i) ? 4.5 : 2.5}
                  fill={anomalyIdx.has(i) ? "#FB7185" : "#38BDF8"}
                />
              ))}
            </svg>
            {result.crossing_estimate && (
              <p className="mt-2 text-xs text-amber-800 dark:text-amber-200">{result.crossing_estimate}</p>
            )}
            <p className="mt-1 text-xs text-[var(--aura-subtle)]">{result.uncertainty_note}</p>
          </div>
        </section>
      )}
    </div>
  );
}
