import { useEffect, useState } from "react";
import { Compass, Loader2, Search } from "lucide-react";
import { api } from "../api";
import type { ProblemClassificationResult, TaxonomyResponse } from "../types";

export function TaxonomyView() {
  const [data, setData] = useState<TaxonomyResponse | null>(null);
  const [filter, setFilter] = useState<"ALL" | "Active" | "Partial" | "Planned">("ALL");
  const [complaint, setComplaint] = useState("");
  const [classified, setClassified] = useState<ProblemClassificationResult | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    void api.taxonomy().then(setData);
  }, []);

  const classify = async () => {
    if (!complaint.trim()) return;
    setLoading(true);
    try {
      setClassified(await api.classifyProblem(complaint.trim()));
    } finally {
      setLoading(false);
    }
  };

  const domains = (data?.domains ?? []).filter(
    (d) => filter === "ALL" || d.status_label === filter,
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header>
        <h1 className="aura-heading text-2xl text-[var(--aura-text)]">
          Universal Problem Universe (32 Domains)
        </h1>
        <p className="mt-1 text-sm text-[var(--aura-muted)]">
          Shared problem ontology across all 32 target domains and 17 universal root-cause
          categories. Capability levels (0–8) are labelled honestly.
        </p>
      </header>

      <section className="aura-panel p-4 space-y-3">
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            value={complaint}
            onChange={(e) => setComplaint(e.target.value)}
            placeholder="Test complaint classifier (e.g., 'My pump vibration is spiking' or 'GPT contradicted my PDF')…"
            className="flex-1 rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 text-sm text-[var(--aura-text)] placeholder:text-[var(--aura-subtle)]"
          />
          <button
            type="button"
            disabled={loading || !complaint.trim()}
            onClick={() => void classify()}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg aura-btn-primary px-4 py-2 text-xs disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
            Classify
          </button>
        </div>
        {classified && (
          <div className="rounded-lg border border-[var(--p-1)] bg-[var(--p-soft)] p-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Compass className="h-4 w-4 text-[var(--p-1)]" />
              <span className="font-semibold text-[var(--aura-text)]">{classified.primary_domain.name}</span>
              <span className="font-mono text-[var(--p-1)]">
                {classified.primary_domain.domain_id} · Level {classified.primary_domain.capability_level}
              </span>
              <span className="rounded-full border border-[var(--aura-border-strong)] px-2 py-0.5 text-[var(--aura-text-soft)]">
                {classified.is_supported_now ? "Supported in v0.1" : "Ontology only (Planned)"}
              </span>
            </div>
            {classified.matched_keywords.length > 0 && (
              <p className="mt-1.5 font-mono text-[11px] text-[var(--aura-muted)]">
                Matched keywords: {classified.matched_keywords.join(", ")}
              </p>
            )}
          </div>
        )}
      </section>

      <div className="flex flex-wrap gap-2">
        {(["ALL", "Active", "Partial", "Planned"] as const).map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => setFilter(f)}
            className={`rounded-md border px-3 py-1 text-xs font-medium ${
              filter === f
                ? "border-[var(--p-1)] bg-[var(--p-soft)] text-[var(--p-1)]"
                : "border-[var(--aura-border)] bg-[var(--aura-surface)] text-[var(--aura-muted)]"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {domains.map((d) => (
          <article key={d.domain_id} className="aura-panel p-3.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[11px] text-[var(--aura-subtle)]">
                {d.domain_id} · {d.priority}
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 font-mono text-[10px] ${
                  d.status_label === "Active"
                    ? "border-emerald-500/30 bg-emerald-500/12 text-emerald-600 dark:text-emerald-300"
                    : d.status_label === "Partial"
                      ? "border-amber-500/30 bg-amber-500/12 text-amber-700 dark:text-amber-300"
                      : "border-[var(--aura-border-strong)] text-[var(--aura-subtle)]"
                }`}
              >
                {d.status_label} · L{d.capability_level}
              </span>
            </div>
            <h2 className="mt-1.5 text-sm font-semibold text-[var(--aura-text)]">{d.name}</h2>
            <p className="mt-1 leading-relaxed text-[var(--aura-muted)]">{d.summary}</p>
          </article>
        ))}
      </div>
    </div>
  );
}
