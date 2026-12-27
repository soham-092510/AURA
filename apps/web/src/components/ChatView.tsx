import { useState } from "react";
import { AlertCircle, Loader2, Send, ShieldCheck } from "lucide-react";
import { api } from "../api";
import type { ChatMessage, ModelInfo } from "../types";
import { AuraOrb } from "./AuraOrb";

interface ChatViewProps {
  models: ModelInfo[];
  defaultModel: string;
  ollamaReachable: boolean;
  onSendToVerify: (text: string) => void;
}

interface Turn extends ChatMessage {
  meta?: string;
}

export function ChatView({
  models,
  defaultModel,
  ollamaReachable,
  onSendToVerify,
}: ChatViewProps) {
  const localModels = models.filter((m) => m.is_local && m.available);
  const [selectedModel, setSelectedModel] = useState(defaultModel);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSend = async () => {
    const trimmed = input.trim();
    if (!trimmed || loading) return;
    setError(null);
    const nextHistory: ChatMessage[] = turns.map(({ role, content }) => ({ role, content }));
    setTurns((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.chat({
        message: trimmed,
        history: nextHistory,
        model: selectedModel || undefined,
      });
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          meta: `${res.provider}:${res.model_used} · ${res.latency_ms.toFixed(0)} ms · ${
            res.is_local ? "local" : "cloud"
          }`,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach model gateway.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-5rem)] max-w-4xl flex-col gap-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="aura-heading text-2xl text-[var(--aura-text)]">Local Assistant</h1>
          <p className="mt-0.5 text-sm text-[var(--aura-muted)]">
            Chat via AURA&apos;s provider-independent Model Gateway (local-first privacy).
          </p>
        </div>
        <select
          aria-label="Select local model"
          value={selectedModel}
          onChange={(e) => setSelectedModel(e.target.value)}
          className="rounded-lg border border-[var(--aura-border-strong)] bg-[var(--aura-surface)] px-3 py-1.5 font-mono text-xs text-[var(--aura-text)]"
        >
          {localModels.length > 0 ? (
            localModels.map((m) => (
              <option key={m.name} value={m.name}>
                {m.name} (local)
              </option>
            ))
          ) : (
            <option value={defaultModel}>{defaultModel} (offline)</option>
          )}
        </select>
      </header>

      {!ollamaReachable && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-800 dark:text-amber-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <span>
            Ollama is not currently reachable. Start Ollama locally to chat, or use the Verify tab
            with deterministic checks and document retrieval.
          </span>
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 space-y-3 overflow-y-auto aura-panel p-4">
        {turns.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-4 text-center text-sm text-[var(--aura-subtle)]">
            <AuraOrb state={loading ? "thinking" : "idle"} size="md" />
            <div>
              <p className="font-semibold text-[var(--aura-text)]">Ready for local conversation</p>
              <p className="mt-1 max-w-md text-xs text-[var(--aura-muted)]">
                Responses generated here stay on your machine. Click &ldquo;Verify response&rdquo;
                on any assistant turn to audit its claims in the Verification Workbench.
              </p>
            </div>
          </div>
        ) : (
          turns.map((turn, idx) => (
            <div
              key={idx}
              className={`rounded-lg border p-3.5 text-sm leading-relaxed ${
                turn.role === "user"
                  ? "ml-8 border-[var(--p-1)] bg-[var(--p-soft)] text-[var(--aura-text)]"
                  : "mr-8 border-[var(--aura-border)] bg-[var(--aura-well)] text-[var(--aura-text)]"
              }`}
            >
              <div className="mb-1.5 flex items-center justify-between gap-2 text-[11px] text-[var(--aura-subtle)]">
                <span className="font-mono uppercase tracking-wider">
                  {turn.role === "user" ? "You" : "AURA"}
                </span>
                {turn.meta && <span className="font-mono">{turn.meta}</span>}
              </div>
              <p className="whitespace-pre-wrap">{turn.content}</p>
              {turn.role === "assistant" && (
                <button
                  type="button"
                  onClick={() => onSendToVerify(turn.content)}
                  className="mt-2.5 inline-flex items-center gap-1.5 rounded-md border border-[var(--aura-border-strong)] bg-[var(--aura-surface)] px-2.5 py-1 text-[11px] font-medium text-[var(--p-1)] transition-colors hover:border-[var(--p-1)] hover:text-[var(--p-1)]"
                >
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Verify response
                </button>
              )}
            </div>
          ))
        )}
        {loading && (
          <div className="mr-8 flex items-center gap-2 rounded-lg border border-[var(--aura-border)] bg-[var(--aura-well)] p-3 text-xs text-[var(--aura-muted)]">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--p-1)]" />
            Generating response locally…
          </div>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/35 bg-rose-500/10 px-3.5 py-2 text-xs text-rose-700 dark:text-rose-200"
        >
          {error}
        </div>
      )}

      {/* Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void handleSend();
        }}
        className="flex items-end gap-2"
      >
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void handleSend();
            }
          }}
          rows={2}
          placeholder="Ask AURA a question (Enter to send, Shift+Enter for newline)…"
          className="flex-1 resize-none rounded-lg border border-[var(--aura-border)] bg-[var(--aura-surface)] px-3.5 py-2.5 text-sm text-[var(--aura-text)] placeholder:text-[var(--aura-subtle)] focus:border-[var(--p-1)]"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          aria-label="Send message"
          className="inline-flex h-[62px] items-center justify-center rounded-lg aura-btn-primary px-4 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
