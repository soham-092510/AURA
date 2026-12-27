import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ChevronDown,
  ChevronRight,
  Copy,
  Check,
  Loader2,
  ShieldCheck,
  Sparkles,
  AlertCircle,
} from "lucide-react";
import { api } from "../api";
import type { DocumentRecord, VerificationReport, VerificationStatus } from "../types";
import { OverallStatusPill, VerdictBadge } from "./VerdictBadge";
import { AuraOrb } from "./AuraOrb";

interface VerifyViewProps {
  documents: DocumentRecord[];
  defaultModel: string;
  ollamaReachable: boolean;
  initialAnswer?: string;
  onReportCreated: (report: VerificationReport) => void;
}

const SAMPLE_DEMO = {
  answer:
    "Python was created by Guido van Rossum in 1991 and is always faster than C++. 15% of 200 is 35. I think Python has a very clean syntax. The global cloud market will reach $2 trillion by 2035.",
  context:
    "Python is a high-level programming language created by Guido van Rossum and first released in 1991. Because Python is interpreted, it is often slower than C++ for compute-intensive tasks and is not always faster than C++.",
};

const COUNT_ITEMS: { key: VerificationStatus; label: string; tone: string }[] = [
  { key: "SUPPORTED", label: "Supported", tone: "text-emerald-600 dark:text-emerald-300" },
  { key: "CONTRADICTED", label: "Contradicted", tone: "text-rose-600 dark:text-rose-300" },
  { key: "CONTEXT_CONFLICT", label: "Context conflict", tone: "text-amber-700 dark:text-amber-300" },
  { key: "INSUFFICIENT_EVIDENCE", label: "Insufficient", tone: "text-[var(--aura-muted)]" },
  { key: "UNVERIFIABLE", label: "Unverifiable", tone: "text-violet-700 dark:text-violet-300" },
  { key: "NOT_APPLICABLE", label: "N/A", tone: "text-[var(--aura-subtle)]" },
];

export function VerifyView({
  documents,
  defaultModel,
  ollamaReachable,
  initialAnswer = "",
  onReportCreated,
}: VerifyViewProps) {
  const [answerText, setAnswerText] = useState(initialAnswer);
  const [question, setQuestion] = useState("");
  const [contextText, setContextText] = useState("");
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [useLlm, setUseLlm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<VerificationReport | null>(null);
  const [expandedClaims, setExpandedClaims] = useState<Record<string, boolean>>({});
  const [copied, setCopied] = useState(false);

  const toggleDoc = (id: string) => {
    setSelectedDocs((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id],
    );
  };

  const toggleClaim = (id: string) => {
    setExpandedClaims((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const loadSample = () => {
    setAnswerText(SAMPLE_DEMO.answer);
    setContextText(SAMPLE_DEMO.context);
    setQuestion("Verify this AI-generated summary about Python and a percentage calculation.");
    setError(null);
  };

  const handleVerify = async () => {
    if (!answerText.trim()) {
      setError("Paste or type an AI-generated answer to verify.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.verify({
        answer_text: answerText,
        question: question.trim() || undefined,
        context_text: contextText.trim() || undefined,
        doc_ids: selectedDocs.length > 0 ? selectedDocs : undefined,
        use_llm: useLlm,
        model: useLlm ? defaultModel : undefined,
      });
      setReport(res);
      const autoExpand: Record<string, boolean> = {};
      for (const c of res.claims) {
        if (c.status === "CONTRADICTED" || c.status === "CONTEXT_CONFLICT" || res.claims.length <= 4) {
          autoExpand[c.claim.claim_id] = true;
        }
      }
      setExpandedClaims(autoExpand);
      onReportCreated(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification request failed.");
    } finally {
      setLoading(false);
    }
  };

  const copyRevised = async () => {
    if (!report) return;
    await navigator.clipboard.writeText(report.revised_answer);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-4">
          <AuraOrb
            state={loading ? "analysing" : report ? "completed" : "idle"}
            size="sm"
            className="hidden shrink-0 sm:inline-flex"
          />
          <div>
            <h1 className="aura-heading text-2xl text-[var(--aura-text)]">
              Claim &amp; Evidence Verification
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-[var(--aura-muted)]">
              Decompose an AI-generated answer into atomic claims and check each statement against
              deterministic tools, supplied context, and uploaded documents. Unmatched claims abstain
              as <span className="font-mono text-xs text-[var(--aura-muted)]">INSUFFICIENT_EVIDENCE</span>.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={loadSample}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-[var(--aura-border-strong)] bg-[var(--aura-surface)] px-3 py-1.5 text-xs font-medium text-[var(--aura-text)] transition-colors hover:border-[var(--p-1)] hover:text-[var(--aura-text)]"
        >
          <Sparkles className="h-3.5 w-3.5 text-[var(--p-1)]" />
          Load demo example
        </button>
      </header>

      {/* Input workspace */}
      <section className="grid gap-4 lg:grid-cols-5">
        <div className="space-y-3 aura-panel p-4 lg:col-span-3">
          <div className="flex items-center justify-between">
            <label htmlFor="answer-input" className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
              AI-Generated Answer to Verify
            </label>
            <span className="font-mono text-[11px] text-[var(--aura-subtle)]">
              {answerText.length} chars
            </span>
          </div>
          <textarea
            id="answer-input"
            value={answerText}
            onChange={(e) => setAnswerText(e.target.value)}
            rows={7}
            placeholder="Paste an answer from ChatGPT, Claude, Gemini, or a local model..."
            className="w-full resize-y rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3.5 py-2.5 text-sm leading-relaxed text-[var(--aura-text)] placeholder:text-[var(--aura-subtle)] focus:border-[var(--p-1)]"
          />
          <div>
            <label htmlFor="question-input" className="block text-[11px] font-medium uppercase tracking-wider text-[var(--aura-subtle)]">
              Original Question (optional)
            </label>
            <input
              id="question-input"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g., Check the math and Python facts in this response"
              className="mt-1.5 w-full rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 text-sm text-[var(--aura-text)] placeholder:text-[var(--aura-subtle)] focus:border-[var(--p-1)]"
            />
          </div>
        </div>

        <div className="flex flex-col justify-between space-y-4 aura-panel p-4 lg:col-span-2">
          <div className="space-y-3">
            <label htmlFor="context-input" className="block text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
              Grounding Context (optional)
            </label>
            <textarea
              id="context-input"
              value={contextText}
              onChange={(e) => setContextText(e.target.value)}
              rows={4}
              placeholder="Paste reference passages, documentation, or earlier statements to compare against..."
              className="w-full resize-y rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2 text-sm leading-relaxed text-[var(--aura-text)] placeholder:text-[var(--aura-subtle)] focus:border-[var(--p-1)]"
            />

            {documents.length > 0 && (
              <div>
                <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-[var(--aura-subtle)]">
                  Filter Uploaded Docs ({selectedDocs.length === 0 ? "all active" : `${selectedDocs.length} selected`})
                </p>
                <div className="flex max-h-24 flex-wrap gap-1.5 overflow-y-auto">
                  {documents.map((d) => {
                    const active = selectedDocs.includes(d.doc_id);
                    return (
                      <button
                        key={d.doc_id}
                        type="button"
                        onClick={() => toggleDoc(d.doc_id)}
                        className={`rounded-md border px-2 py-1 font-mono text-[11px] transition-colors ${
                          active
                            ? "border-[var(--p-1)] bg-[var(--p-soft)] text-[var(--p-1)]"
                            : "border-[var(--aura-border)] bg-[var(--aura-well)] text-[var(--aura-muted)] hover:border-[var(--aura-border-strong)]"
                        }`}
                      >
                        {d.filename}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-2.5 text-xs">
              <input
                type="checkbox"
                checked={useLlm}
                disabled={!ollamaReachable}
                onChange={(e) => setUseLlm(e.target.checked)}
                className="mt-0.5 accent-[var(--p-1)]"
              />
              <span>
                <span className="font-medium text-[var(--aura-text)]">
                  Use local LLM for claim extraction
                </span>
                <span className="mt-0.5 block text-[11px] text-[var(--aura-subtle)]">
                  {ollamaReachable
                    ? `Optional (${defaultModel}). Falls back to deterministic parser if JSON fails.`
                    : "Local Ollama offline — deterministic extractor will be used."}
                </span>
              </span>
            </label>
          </div>

          <button
            type="button"
            onClick={handleVerify}
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg aura-btn-primary px-4 py-2.5 text-sm disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Verifying claims…
              </>
            ) : (
              <>
                <ShieldCheck className="h-4 w-4" />
                Run Verification
              </>
            )}
          </button>
        </div>
      </section>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Report output */}
      <AnimatePresence mode="wait">
        {report && (
          <motion.section
            key={report.report_id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.22 }}
            className="space-y-4"
          >
            {/* Summary strip */}
            <div className="aura-panel p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2.5">
                  <OverallStatusPill status={report.overall_status} />
                  <span className="font-mono text-xs text-[var(--aura-subtle)]">
                    {report.report_id}
                  </span>
                  <span className="font-mono text-xs text-[var(--aura-subtle)]">
                    · {report.extraction_method}
                    {report.model_used ? ` (${report.model_used})` : ""}
                  </span>
                  <span className="font-mono text-xs text-[var(--aura-subtle)]">
                    · {report.latency_ms.toFixed(0)} ms
                  </span>
                </div>
                <span className="text-xs text-[var(--aura-muted)]">
                  {report.claims.length} atomic claim{report.claims.length === 1 ? "" : "s"}
                </span>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
                {COUNT_ITEMS.map((item) => (
                  <div
                    key={item.key}
                    className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] px-3 py-2"
                  >
                    <p className="text-[11px] text-[var(--aura-subtle)]">{item.label}</p>
                    <p className={`mt-0.5 font-mono text-lg font-semibold ${item.tone}`}>
                      {report.counts[item.key] ?? 0}
                    </p>
                  </div>
                ))}
              </div>

              {report.warnings.length > 0 && (
                <div className="mt-3 rounded-lg border border-amber-500/25 bg-amber-500/8 px-3 py-2 text-xs text-amber-800 dark:text-amber-200">
                  {report.warnings.join(" ")}
                </div>
              )}
            </div>

            {/* Claim-level evidence breakdown */}
            <div className="space-y-2.5">
              <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
                Claim-Level Evidence Breakdown
              </h2>
              {report.claims.map((item) => {
                const isOpen = !!expandedClaims[item.claim.claim_id];
                return (
                  <article
                    key={item.claim.claim_id}
                    className="overflow-hidden aura-panel"
                  >
                    <button
                      type="button"
                      onClick={() => toggleClaim(item.claim.claim_id)}
                      className="flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-[var(--aura-surface-2)]"
                    >
                      <span className="mt-0.5 text-[var(--aura-subtle)]">
                        {isOpen ? (
                          <ChevronDown className="h-4 w-4" />
                        ) : (
                          <ChevronRight className="h-4 w-4" />
                        )}
                      </span>
                      <div className="min-w-0 flex-1 space-y-1.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-[var(--p-1)]">
                            {item.claim.claim_id}
                          </span>
                          <VerdictBadge status={item.status} />
                          <span className="rounded border border-[var(--aura-border)] bg-[var(--aura-well)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--aura-muted)]">
                            {item.claim.claim_type}
                          </span>
                          <span className="font-mono text-[11px] text-[var(--aura-subtle)]">
                            conf {(item.confidence * 100).toFixed(0)}%
                          </span>
                        </div>
                        <p className="text-sm text-[var(--aura-text)]">{item.claim.text}</p>
                      </div>
                    </button>

                    <AnimatePresence initial={false}>
                      {isOpen && (
                        <motion.div
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: "auto", opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                          transition={{ duration: 0.18 }}
                          className="overflow-hidden border-t border-[var(--aura-border)] bg-[var(--aura-well)]"
                        >
                          <div className="space-y-3 p-4 text-sm">
                            <div>
                              <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--aura-subtle)]">
                                Rationale ({item.method})
                              </span>
                              <p className="mt-1 text-[var(--aura-text-soft)]">{item.rationale}</p>
                            </div>

                            {item.suggested_correction && (
                              <div className="rounded-lg border border-[var(--p-1)] bg-[var(--p-soft)] p-3">
                                <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--p-1)]">
                                  Suggested Correction
                                </span>
                                <p className="mt-1 text-sm text-[var(--aura-text)]">
                                  {item.suggested_correction}
                                </p>
                              </div>
                            )}

                            <div>
                              <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--aura-subtle)]">
                                Evidence Provenance ({item.evidence.length})
                              </span>
                              {item.evidence.length === 0 ? (
                                <p className="mt-1 text-xs italic text-[var(--aura-subtle)]">
                                  No matching evidence found. AURA never fabricates citations.
                                </p>
                              ) : (
                                <div className="mt-2 space-y-2">
                                  {item.evidence.map((ev) => (
                                    <div
                                      key={ev.evidence_id}
                                      className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-surface)] p-3"
                                    >
                                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                                        <span className="font-medium text-[var(--aura-text)]">
                                          {ev.source_name}{" "}
                                          <span className="font-mono text-[11px] text-[var(--aura-subtle)]">
                                            ({ev.location})
                                          </span>
                                        </span>
                                        <span className="font-mono text-[11px] text-[var(--p-1)]">
                                          rel {(ev.relevance_score * 100).toFixed(0)}%
                                        </span>
                                      </div>
                                      <blockquote className="mt-1.5 border-l-2 border-[var(--aura-border-strong)] pl-3 font-mono text-xs leading-relaxed text-[var(--aura-text-soft)]">
                                        {ev.passage}
                                      </blockquote>
                                      <p className="mt-1.5 text-[11px] text-[var(--aura-subtle)]">
                                        {ev.reliability_note}
                                      </p>
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </article>
                );
              })}
            </div>

            {/* Revised answer & honest limitations */}
            <div className="grid gap-4 lg:grid-cols-3">
              <div className="aura-panel p-4 lg:col-span-2">
                <div className="flex items-center justify-between">
                  <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
                    Evidence-Grounded Revised Answer
                  </h2>
                  <button
                    type="button"
                    onClick={copyRevised}
                    className="inline-flex items-center gap-1 rounded-md border border-[var(--aura-border-strong)] px-2 py-1 text-[11px] text-[var(--aura-text-soft)] hover:text-[var(--aura-text)]"
                  >
                    {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
                    {copied ? "Copied" : "Copy"}
                  </button>
                </div>
                <pre className="mt-3 whitespace-pre-wrap rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-3.5 font-sans text-sm leading-relaxed text-[var(--aura-text)]">
                  {report.revised_answer}
                </pre>
              </div>
              <div className="aura-panel p-4">
                <h2 className="text-xs font-medium uppercase tracking-wider text-[var(--aura-muted)]">
                  Known Limitations
                </h2>
                <ul className="mt-3 space-y-2 text-xs leading-relaxed text-[var(--aura-muted)]">
                  {report.limitations.map((lim, i) => (
                    <li key={i} className="flex gap-2">
                      <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-sky-400/70" />
                      <span>{lim}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </motion.section>
        )}
      </AnimatePresence>
    </div>
  );
}
