import type {
  AuditEntry,
  BenchmarkResult,
  ChatMessage,
  ChatResponse,
  DiagnosticSession,
  DocumentRecord,
  HealthResponse,
  InjectionScanResult,
  ModelsResponse,
  PrivacySettings,
  ProblemClassificationResult,
  ReportSummary,
  TaxonomyResponse,
  VerificationReport,
} from "./types";

const BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: init?.body instanceof FormData
      ? init.headers
      : {
          "Content-Type": "application/json",
          ...(init?.headers ?? {}),
        },
  });

  if (!res.ok) {
    let detail = `Request failed (HTTP ${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (typeof data?.error === "string") {
        detail = data.error;
      }
    } catch {
      // keep fallback detail
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  models: () => request<ModelsResponse>("/models"),
  privacy: () => request<PrivacySettings>("/privacy"),
  audit: (limit = 40) => request<{ entries: AuditEntry[] }>(`/audit?limit=${limit}`),

  chat: (payload: {
    message: string;
    history: ChatMessage[];
    model?: string;
  }) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  verify: (payload: {
    answer_text: string;
    question?: string;
    context_text?: string;
    conversation_history?: ChatMessage[];
    doc_ids?: string[];
    use_llm: boolean;
    model?: string;
  }) =>
    request<VerificationReport>("/verify", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listDocuments: () => request<DocumentRecord[]>("/documents"),
  uploadDocument: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentRecord>("/documents/upload", {
      method: "POST",
      body: form,
    });
  },
  deleteDocument: (docId: string) =>
    request<{ deleted: boolean; doc_id: string }>(`/documents/${encodeURIComponent(docId)}`, {
      method: "DELETE",
    }),

  listReports: (limit = 50) => request<ReportSummary[]>(`/reports?limit=${limit}`),
  getReport: (reportId: string) =>
    request<VerificationReport>(`/reports/${encodeURIComponent(reportId)}`),

  taxonomy: () => request<TaxonomyResponse>("/taxonomy"),
  classifyProblem: (complaint: string) =>
    request<ProblemClassificationResult>("/taxonomy/classify", {
      method: "POST",
      body: JSON.stringify({ complaint }),
    }),

  startDiagnostic: (payload: {
    workflow_type: string;
    complaint?: string;
    payload?: Record<string, unknown>;
  }) =>
    request<DiagnosticSession>("/diagnostics/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listDiagnostics: () => request<Record<string, unknown>[]>("/diagnostics"),
  approveAction: (sessionId: string, actionId: string, approved: boolean) =>
    request<DiagnosticSession>(`/diagnostics/${encodeURIComponent(sessionId)}/approve`, {
      method: "POST",
      body: JSON.stringify({ action_id: actionId, approved }),
    }),
  executeAction: (sessionId: string, actionId: string, dryRun: boolean) =>
    request<DiagnosticSession>(`/actions/${encodeURIComponent(actionId)}/execute`, {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId, dry_run: dryRun }),
    }),
  rollbackAction: (sessionId: string, actionId: string) =>
    request<DiagnosticSession>(`/actions/${encodeURIComponent(actionId)}/rollback`, {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId }),
    }),

  scanInjection: (text: string) =>
    request<InjectionScanResult>("/security/scan-injection", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  analyzeMachina: (payload: {
    machine_name: string;
    metric_name: string;
    unit: string;
    values: number[];
    warning_threshold?: number;
  }) =>
    request<DiagnosticSession>("/telemetry/machina", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  runBenchmark: () =>
    request<BenchmarkResult>("/benchmarks/run", {
      method: "POST",
    }),

  // One-chat Head Agent & ChatGPT-style conversation API
  listConversations: (q = "") =>
    request<{ conversation_id: string; title: string; created_at: string; updated_at: string }[]>(
      `/conversations${q ? `?q=${encodeURIComponent(q)}` : ""}`,
    ),
  createConversation: (title = "New chat") =>
    request<{ conversation_id: string; title: string; created_at: string; updated_at: string }>(
      "/conversations",
      { method: "POST", body: JSON.stringify({ title }) },
    ),
  getConversation: (id: string) =>
    request<{
      conversation: { conversation_id: string; title: string };
      messages: {
        message_id: number;
        role: "user" | "assistant" | "system";
        content: string;
        created_at: string;
        meta: Record<string, unknown>;
      }[];
    }>(`/conversations/${encodeURIComponent(id)}`),
  renameConversation: (id: string, title: string) =>
    request<{ updated: boolean }>(`/conversations/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),
  deleteConversation: (id: string) =>
    request<{ deleted: boolean }>(`/conversations/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
  sendAgentMessage: (payload: {
    conversation_id?: string | null;
    message: string;
    attachment_text?: string;
    attachment_name?: string;
  }) =>
    request<{
      conversation_id: string;
      task_id: string;
      assistant_message: string;
      spoken_summary: string;
      status: string;
      verified: boolean;
      steps: {
        step_id: string;
        tool: string;
        friendly_label: string;
        status: string;
        duration_ms: number;
        summary: string;
        reason?: string;
        technical: Record<string, unknown>;
      }[];
      approval?: {
        task_id: string;
        title: string;
        what_will_change: string;
        why_needed: string;
        possible_consequences: string;
        reversible: boolean;
        status: string;
        planned_steps: { tool: string; label: string }[];
      } | null;
      solution_comparison?: {
        problem_summary: string;
        recommendation_note: string;
        options: {
          option_id: string;
          title: string;
          risk: string;
          reversible: boolean;
          effort_time: string;
          cost: string;
          expected_impact: string;
          tradeoff: string;
          recommended: boolean;
        }[];
      } | null;
      autonomy_level?: string;
      frozen?: boolean;
      frozen_at_epoch_ms?: number | null;
      latency_ms?: number;
      suggested_followups: string[];
    }>("/agent/message", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approveAgentTask: (taskId: string, approved: boolean) =>
    request<{
      conversation_id: string;
      task_id: string;
      assistant_message: string;
      spoken_summary: string;
      status: string;
      verified: boolean;
      steps: {
        step_id: string;
        tool: string;
        friendly_label: string;
        status: string;
        duration_ms: number;
        summary: string;
        reason?: string;
        technical: Record<string, unknown>;
      }[];
      approval?: Record<string, unknown> | null;
    }>(`/agent/tasks/${encodeURIComponent(taskId)}/approve`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    }),
  cancelAgentTask: (taskId: string) =>
    request<{ cancelled: boolean }>(`/agent/tasks/${encodeURIComponent(taskId)}/cancel`, {
      method: "POST",
    }),
  getDeviceProfile: () =>
    request<{ stored: boolean; profile: Record<string, unknown> | null }>("/agent/device-profile"),
  refreshDeviceProfile: () =>
    request<{ stored: boolean; profile: Record<string, unknown> | null }>(
      "/agent/device-profile/refresh",
      { method: "POST" },
    ),
  deleteDeviceProfile: () =>
    request<{ deleted: boolean }>("/agent/device-profile", { method: "DELETE" }),
  getAgentState: () =>
    request<{
      frozen: boolean;
      autonomy_level: "STRICT" | "GUIDED" | "TRUSTED" | "TURBO";
      active_task_id: string | null;
      last_command: string | null;
    }>("/agent/state"),
  freezeAgent: (command = "STOP", reason = "User issued STOP command") =>
    request<{
      frozen: boolean;
      frozen_at_epoch_ms: number;
      message: string;
      autonomy_level: string;
    }>("/agent/freeze", {
      method: "POST",
      body: JSON.stringify({ command, reason }),
    }),
  resumeAgent: () =>
    request<{ frozen: boolean; autonomy_level: string }>("/agent/resume", {
      method: "POST",
    }),
  setAgentAutonomy: (level: "STRICT" | "GUIDED" | "TRUSTED" | "TURBO") =>
    request<{ autonomy_level: "STRICT" | "GUIDED" | "TRUSTED" | "TURBO" }>("/agent/autonomy", {
      method: "POST",
      body: JSON.stringify({ level }),
    }),

  // LLM Provider Plugin Manager & DPAPI-protected API keys
  listProviders: () =>
    request<{ storage_backend: string; providers: ProviderPlugin[] }>("/providers"),
  connectProviderKey: (
    providerId: string,
    payload: { api_key: string; base_url?: string; selected_model?: string; enable?: boolean },
  ) =>
    request<{ connected: boolean; provider: ProviderPlugin }>(
      `/providers/${encodeURIComponent(providerId)}/connect`,
      { method: "POST", body: JSON.stringify(payload) },
    ),
  updateProvider: (
    providerId: string,
    payload: { enabled?: boolean; selected_model?: string; role?: string; base_url?: string },
  ) =>
    request<{ updated: boolean; provider: ProviderPlugin }>(
      `/providers/${encodeURIComponent(providerId)}`,
      { method: "PATCH", body: JSON.stringify(payload) },
    ),
  testProvider: (providerId: string) =>
    request<{
      ok: boolean;
      status: string;
      error: string | null;
      error_detail?: {
        provider: string;
        model: string;
        category: string;
        http_status: number | null;
        safe_message: string;
        retryable: boolean;
        suggested_resolution: string;
      } | null;
      stages?: { stage: string; label: string; ok: boolean }[];
      models: string[];
      generation_sample?: string | null;
      latency_ms?: number | null;
      provider: ProviderPlugin;
    }>(
      `/providers/${encodeURIComponent(providerId)}/test`,
      { method: "POST" },
    ),
  deleteProviderKey: (providerId: string) =>
    request<{ deleted: boolean; provider: ProviderPlugin }>(
      `/providers/${encodeURIComponent(providerId)}/key`,
      { method: "DELETE" },
    ),
};

export interface ProviderPlugin {
  provider_id: string;
  display_name: string;
  vendor: string;
  description: string;
  is_local: boolean;
  requires_api_key: boolean;
  key_page_url: string;
  docs_url: string;
  supports_custom_base_url: boolean;
  base_url: string;
  selected_model: string;
  suggested_models: string[];
  capabilities: string[];
  role: string;
  enabled: boolean;
  ready: boolean;
  has_key: boolean;
  key_mask: string;
  key_source: string;
  storage_backend: string;
  last_tested_at: string | null;
  last_status: string;
  last_error: string | null;
}
