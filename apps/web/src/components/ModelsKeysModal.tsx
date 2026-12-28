import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  CheckCircle2,
  ExternalLink,
  KeyRound,
  Loader2,
  Lock,
  Power,
  RefreshCw,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import { api, type ProviderPlugin } from "../api";

interface Props {
  onClose: () => void;
  onProvidersChanged?: () => void;
}

export function ModelsKeysModal({ onClose, onProvidersChanged }: Props) {
  const [providers, setProviders] = useState<ProviderPlugin[]>([]);
  const [storageBackend, setStorageBackend] = useState("windows_dpapi");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [keyDrafts, setKeyDrafts] = useState<Record<string, string>>({});
  const [baseDrafts, setBaseDrafts] = useState<Record<string, string>>({});
  const [discovered, setDiscovered] = useState<Record<string, string[]>>({});
  const [stageLogs, setStageLogs] = useState<Record<string, { stage: string; label: string; ok: boolean }[]>>({});
  const [feedback, setFeedback] = useState<Record<string, { ok: boolean; msg: string; resolution?: string }>>({});
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listProviders();
      setProviders(res.providers);
      setStorageBackend(res.storage_backend);
      setBaseDrafts(
        Object.fromEntries(res.providers.map((p) => [p.provider_id, p.base_url])),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load AI model plugins.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const replaceProvider = (updated: ProviderPlugin) => {
    setProviders((prev) =>
      prev.map((p) => (p.provider_id === updated.provider_id ? updated : p)),
    );
  };

  const handleSaveKey = async (p: ProviderPlugin) => {
    const rawKey = (keyDrafts[p.provider_id] ?? "").trim();
    if (!rawKey) return;
    setBusyId(p.provider_id);
    setStageLogs((s) => ({ ...s, [p.provider_id]: [] }));
    setFeedback((f) => ({
      ...f,
      [p.provider_id]: { ok: true, msg: "Saving securely & testing connection…" },
    }));
    try {
      const res = await api.connectProviderKey(p.provider_id, {
        api_key: rawKey,
        base_url: p.supports_custom_base_url ? baseDrafts[p.provider_id] : undefined,
        enable: true,
      });
      // Immediately clear plaintext draft from memory/DOM!
      setKeyDrafts((d) => ({ ...d, [p.provider_id]: "" }));
      replaceProvider(res.provider);
      // Automatically run real auth → model → generation test so setup is truly 1 click!
      const testRes = await api.testProvider(p.provider_id);
      replaceProvider(testRes.provider);
      if (testRes.models.length > 0) {
        setDiscovered((prev) => ({ ...prev, [p.provider_id]: testRes.models }));
      }
      if (testRes.stages) {
        setStageLogs((s) => ({ ...s, [p.provider_id]: testRes.stages ?? [] }));
      }
      const det = testRes.error_detail;
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: {
          ok: testRes.ok,
          msg: testRes.ok
            ? `Saved & Ready! Replied "${testRes.generation_sample ?? "OK"}" in ${Math.round(testRes.latency_ms ?? 0)} ms. You won't need to enter this key again.`
            : `Key saved, but test failed: ${det?.http_status ? `HTTP ${det.http_status} · ` : ""}${det?.safe_message ?? testRes.error ?? "Check key or model."}`,
          resolution: det?.suggested_resolution,
        },
      }));
      onProvidersChanged?.();
    } catch (err) {
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: { ok: false, msg: err instanceof Error ? err.message : "Failed to save key." },
      }));
    } finally {
      setBusyId(null);
    }
  };

  const handleToggle = async (p: ProviderPlugin) => {
    setBusyId(p.provider_id);
    try {
      const res = await api.updateProvider(p.provider_id, { enabled: !p.enabled });
      replaceProvider(res.provider);
      onProvidersChanged?.();
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: {
          ok: true,
          msg: res.provider.enabled ? "Plugin enabled." : "Plugin paused (OFF).",
        },
      }));
    } catch (err) {
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: { ok: false, msg: err instanceof Error ? err.message : "Could not toggle." },
      }));
    } finally {
      setBusyId(null);
    }
  };

  const handleUpdateField = async (
    p: ProviderPlugin,
    patch: { selected_model?: string; role?: string; base_url?: string },
  ) => {
    setBusyId(p.provider_id);
    try {
      const res = await api.updateProvider(p.provider_id, patch);
      replaceProvider(res.provider);
    } catch (err) {
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: { ok: false, msg: err instanceof Error ? err.message : "Update failed." },
      }));
    } finally {
      setBusyId(null);
    }
  };

  const handleTest = async (p: ProviderPlugin) => {
    setBusyId(p.provider_id);
    setStageLogs((s) => ({ ...s, [p.provider_id]: [] }));
    setFeedback((f) => ({ ...f, [p.provider_id]: { ok: true, msg: "Running auth → model → real generation test…" } }));
    try {
      const res = await api.testProvider(p.provider_id);
      replaceProvider(res.provider);
      if (res.models.length > 0) {
        setDiscovered((prev) => ({ ...prev, [p.provider_id]: res.models }));
      }
      if (res.stages) {
        setStageLogs((s) => ({ ...s, [p.provider_id]: res.stages ?? [] }));
      }
      const det = res.error_detail;
      onProvidersChanged?.();
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: {
          ok: res.ok,
          msg: res.ok
            ? `Connected & Working! Replied "${res.generation_sample ?? "OK"}" in ${Math.round(res.latency_ms ?? 0)} ms (${res.models.length} models).`
            : `${det?.http_status ? `HTTP ${det.http_status} · ` : ""}${det?.category ?? res.status}: ${det?.safe_message ?? res.error ?? "Generation test failed."}`,
          resolution: det?.suggested_resolution,
        },
      }));
    } catch (err) {
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: { ok: false, msg: err instanceof Error ? err.message : "Test failed." },
      }));
    } finally {
      setBusyId(null);
    }
  };

  const handleDeleteKey = async (p: ProviderPlugin) => {
    setBusyId(p.provider_id);
    try {
      const res = await api.deleteProviderKey(p.provider_id);
      replaceProvider(res.provider);
      onProvidersChanged?.();
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: { ok: true, msg: "Stored key removed and plugin turned OFF." },
      }));
    } catch (err) {
      setFeedback((f) => ({
        ...f,
        [p.provider_id]: { ok: false, msg: err instanceof Error ? err.message : "Delete failed." },
      }));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
    >
      <motion.div
        initial={{ scale: 0.96, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.96, opacity: 0 }}
        className="aura-panel flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-[var(--aura-border)] px-5 py-4">
          <div>
            <h2 className="aura-heading flex items-center gap-2 text-lg text-[var(--aura-text)]">
              <KeyRound className="h-5 w-5" style={{ color: "var(--p-1)" }} />
              AI Models &amp; API Key Plugins
            </h2>
            <p className="mt-1 text-xs text-[var(--aura-muted)]">
              Connect your own API keys directly from each provider&apos;s official website, then
              toggle any LLM <strong>ON</strong> or <strong>OFF</strong> like a plugin.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Models and Keys"
            className="aura-btn-secondary shrink-0 p-1.5"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Security Notice */}
        <div className="flex items-center gap-2 border-b border-[var(--aura-border)] bg-[var(--aura-well)] px-5 py-2 text-[11px] text-[var(--aura-muted)]">
          <Lock className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--p-1)" }} />
          <span>
            {storageBackend === "windows_dpapi"
              ? "Keys are encrypted with Windows DPAPI bound to your Windows user account — never stored in browser localStorage, SQLite, or logs."
              : "Keys are held in session memory only (never written plaintext to disk)."}
          </span>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-3 overflow-y-auto p-5">
          {error && (
            <div className="aura-badge-err rounded-xl border px-3 py-2 text-xs">{error}</div>
          )}

          {loading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-[var(--aura-muted)]">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading provider plugins…
            </div>
          ) : (
            providers.map((p) => {
              const isBusy = busyId === p.provider_id;
              const modelOptions = Array.from(
                new Set([
                  p.selected_model,
                  ...(discovered[p.provider_id] ?? []),
                  ...p.suggested_models,
                ].filter(Boolean)),
              );
              const fb = feedback[p.provider_id];
              const badgeClass = p.last_status === "connected_working"
                ? "aura-badge-ok"
                : ["invalid_credentials", "unsupported_model", "rate_limited", "quota_billing", "timeout", "network_error", "malformed_response", "provider_unavailable", "bad_request", "failed", "unknown_error"].includes(p.last_status)
                  ? "aura-badge-err"
                  : p.is_local || p.has_key
                    ? "aura-badge-warn"
                    : "aura-badge-neu";
              const statusLabel = p.last_status === "connected_working"
                ? "Connected & Working"
                : p.last_status === "unsupported_model"
                  ? "Unsupported model"
                  : p.last_status === "invalid_credentials"
                    ? "Invalid key"
                    : p.last_status === "rate_limited"
                      ? "Rate limited"
                      : p.last_status === "quota_billing"
                        ? "Quota / billing"
                        : p.last_status === "credentials_saved"
                          ? `Saved — click Test (${p.key_mask})`
                          : p.has_key
                            ? `${p.last_status} (${p.key_mask})`
                            : p.is_local
                              ? "Ready (untested)"
                              : "No key yet";

              return (
                <div
                  key={p.provider_id}
                  className="aura-well space-y-3 rounded-2xl border border-[var(--aura-border)] p-4"
                >
                  {/* Top Row */}
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-[var(--aura-text)]">
                          {p.display_name}
                        </span>
                        <span className="aura-badge aura-badge-neu px-2 py-0.5 text-[10px]">
                          {p.is_local ? "Local · Private" : "Cloud · API Key"}
                        </span>
                        <span className={`aura-badge ${badgeClass} px-2 py-0.5 text-[10px]`}>
                          {statusLabel}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-[var(--aura-muted)]">{p.description}</p>
                    </div>

                    <div className="flex items-center gap-2">
                      <a
                        href={p.key_page_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="aura-btn-secondary inline-flex items-center gap-1 px-2.5 py-1.5 text-[11px] font-medium"
                      >
                        {p.is_local ? "Install / Docs" : "Get API key"}
                        <ExternalLink className="h-3 w-3" />
                      </a>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleToggle(p)}
                        title={p.enabled ? "Turn plugin OFF" : "Turn plugin ON"}
                        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-semibold transition-all ${
                          p.enabled
                            ? "border-emerald-500/50 bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
                            : "border-[var(--aura-border)] bg-[var(--aura-surface)] text-[var(--aura-muted)]"
                        }`}
                      >
                        <Power className="h-3 w-3" />
                        {p.enabled ? "ON" : "OFF"}
                      </button>
                    </div>
                  </div>

                  {/* Key Input Row (for API-key providers) */}
                  {!p.is_local && (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="password"
                        autoComplete="off"
                        value={keyDrafts[p.provider_id] ?? ""}
                        onChange={(e) =>
                          setKeyDrafts((d) => ({ ...d, [p.provider_id]: e.target.value }))
                        }
                        placeholder={
                          p.has_key
                            ? `Replace stored key (${p.key_mask})…`
                            : `Paste your ${p.vendor} API key…`
                        }
                        className="aura-input min-w-[200px] flex-1 px-3 py-1.5 font-mono text-xs"
                      />
                      <button
                        type="button"
                        disabled={isBusy || !(keyDrafts[p.provider_id] ?? "").trim()}
                        onClick={() => void handleSaveKey(p)}
                        className="aura-btn-primary px-3 py-1.5 text-xs disabled:opacity-45"
                      >
                        {isBusy ? "Saving…" : p.has_key ? "Update & Verify" : "Save & Verify"}
                      </button>
                      {p.has_key && p.key_source !== "env" && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleDeleteKey(p)}
                          title="Remove stored key"
                          className="aura-btn-secondary p-1.5 text-rose-500"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  )}

                  {/* Custom Base URL (Ollama / OpenAI-compatible) */}
                  {p.supports_custom_base_url && (
                    <div className="flex flex-wrap items-center gap-2">
                      <label className="text-[11px] font-medium text-[var(--aura-muted)]">
                        Endpoint:
                      </label>
                      <input
                        type="text"
                        value={baseDrafts[p.provider_id] ?? p.base_url}
                        onChange={(e) =>
                          setBaseDrafts((d) => ({ ...d, [p.provider_id]: e.target.value }))
                        }
                        onBlur={() => {
                          const next = (baseDrafts[p.provider_id] ?? "").trim();
                          if (next && next !== p.base_url) {
                            void handleUpdateField(p, { base_url: next });
                          }
                        }}
                        className="aura-input min-w-[220px] flex-1 px-2.5 py-1 font-mono text-[11px]"
                      />
                    </div>
                  )}

                  {/* Model + Role + Test Row */}
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      aria-label={`${p.display_name} model`}
                      value={p.selected_model}
                      onChange={(e) =>
                        void handleUpdateField(p, { selected_model: e.target.value })
                      }
                      className="aura-input min-w-[180px] flex-1 px-2.5 py-1.5 text-xs"
                    >
                      {modelOptions.map((m) => (
                        <option key={m} value={m}>
                          {m}
                        </option>
                      ))}
                    </select>

                    <select
                      aria-label={`${p.display_name} role`}
                      value={p.role}
                      onChange={(e) => void handleUpdateField(p, { role: e.target.value })}
                      className="aura-input px-2.5 py-1.5 text-xs"
                    >
                      <option value="primary">Primary</option>
                      <option value="fast">Fast</option>
                      <option value="reasoning">Reasoning</option>
                      <option value="fallback">Fallback</option>
                      <option value="general">General</option>
                    </select>

                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleTest(p)}
                      className="aura-btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium"
                    >
                      {isBusy ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <RefreshCw className="h-3.5 w-3.5" />
                      )}
                      Test
                    </button>
                  </div>

                  {/* Per-provider feedback + live 4-stage verification */}
                  {fb && (
                    <div
                      className={`space-y-1 text-[11px] ${
                        fb.ok ? "text-emerald-600 dark:text-emerald-400" : "text-rose-500"
                      }`}
                    >
                      <div className="flex items-start gap-1.5">
                        {fb.ok ? (
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        ) : (
                          <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                        )}
                        <span>{fb.msg}</span>
                      </div>
                      {fb.resolution && !fb.ok && (
                        <p className="pl-5 text-[10px] text-[var(--aura-muted)]">
                          Fix: {fb.resolution}
                        </p>
                      )}
                    </div>
                  )}
                  {stageLogs[p.provider_id] && stageLogs[p.provider_id].length > 0 && (
                    <div className="space-y-0.5 rounded-lg bg-black/5 px-2.5 py-1.5 text-[10px] text-[var(--aura-muted)]">
                      {stageLogs[p.provider_id].map((st, idx) => (
                        <div key={idx} className="flex items-center gap-1.5">
                          <span
                            className={`inline-block h-1.5 w-1.5 rounded-full ${
                              st.ok ? "bg-emerald-500" : "bg-rose-500"
                            }`}
                          />
                          <span>{st.label}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* Honest Footer */}
        <div className="border-t border-[var(--aura-border)] px-5 py-3 text-[11px] text-[var(--aura-subtle)]">
          AURA cannot issue provider API keys on your behalf — clicking <strong>Get API key</strong>{" "}
          opens the official site so you create and control your own key. Cloud plugins stay{" "}
          <strong>OFF</strong> until you add a key and enable them.
        </div>
      </motion.div>
    </motion.div>
  );
}
