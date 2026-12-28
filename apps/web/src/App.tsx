import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import {
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  HelpCircle,
  KeyRound,
  Laptop,
  Maximize2,
  Menu,
  Mic,
  MicOff,
  Minimize2,
  Moon,
  Palette,
  Paperclip,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Square,
  Sun,
  Trash2,
  Volume2,
  VolumeX,
  X,
  XCircle,
  Zap,
} from "lucide-react";
import { api } from "./api";
import { AmbientBackdrop } from "./components/AmbientBackdrop";
import { AuraOrb, type OrbState } from "./components/AuraOrb";
import { CommandsGuideModal } from "./components/CommandsGuideModal";
import { FreezeOverlay } from "./components/FreezeOverlay";
import { ModelsKeysModal } from "./components/ModelsKeysModal";
import { ThemeStudioView } from "./components/ThemeStudioView";
import { isLocalStopPhrase, useVoice } from "./hooks/useVoice";
import { useTheme } from "./theme/ThemeProvider";
import type { HealthResponse } from "./types";

interface ConvSummary {
  conversation_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

interface StepTrace {
  step_id: string;
  tool: string;
  friendly_label: string;
  status: string;
  duration_ms: number;
  summary: string;
  reason?: string;
  technical: Record<string, unknown>;
}

interface ApprovalInfo {
  task_id: string;
  title: string;
  what_will_change: string;
  why_needed: string;
  possible_consequences: string;
  reversible: boolean;
  status: string;
  planned_steps?: { tool: string; label: string }[];
}

interface SolutionOption {
  option_id: string;
  title: string;
  risk: string;
  reversible: boolean;
  effort_time: string;
  cost: string;
  expected_impact: string;
  tradeoff: string;
  recommended: boolean;
}

interface SolutionComparison {
  problem_summary: string;
  recommendation_note: string;
  options: SolutionOption[];
}

interface ChatItem {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  status?: string;
  verified?: boolean;
  spoken_summary?: string;
  attachment_name?: string;
  steps?: StepTrace[];
  approval?: ApprovalInfo | null;
  solution_comparison?: SolutionComparison | null;
  suggested_followups?: string[];
}

const STARTERS = [
  "Who supplies my internet?",
  "Check my Wi-Fi adapter details",
  "My laptop is slow. Find out why.",
  "My camera isn't working. Diagnose it.",
];

function getGreeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  return "Good evening";
}

function renderRichText(text: string) {
  return text.split("\n").map((line, i) => {
    const isBullet = line.trim().startsWith("- ");
    const cleanLine = isBullet ? line.trim().slice(2) : line;
    const parts = cleanLine.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
    const rendered = parts.map((part, j) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return <strong key={j} className="font-semibold text-[var(--aura-text)]">{part.slice(2, -2)}</strong>;
      }
      if (part.startsWith("`") && part.endsWith("`")) {
        return (
          <code
            key={j}
            className="rounded-md bg-[var(--aura-well)] px-1.5 py-0.5 font-mono text-[12px] text-[var(--p-1)]"
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
        return <em key={j} className="italic opacity-90">{part.slice(1, -1)}</em>;
      }
      return <span key={j}>{part}</span>;
    });

    if (!cleanLine.trim()) return <div key={i} className="h-2" />;
    if (isBullet) {
      return (
        <div key={i} className="flex gap-2 pl-1 leading-relaxed">
          <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: "var(--p-1)" }} />
          <span>{rendered}</span>
        </div>
      );
    }
    return <p key={i} className="leading-relaxed">{rendered}</p>;
  });
}

export function App() {
  const { resolvedAppearance, updateTheme } = useTheme();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileDrawer, setMobileDrawer] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [conversations, setConversations] = useState<ConvSummary[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatItem[]>([]);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");

  const [input, setInput] = useState("");
  const [attachment, setAttachment] = useState<{ name: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [expandedSteps, setExpandedSteps] = useState<Record<string, boolean>>({});
  const [showTech, setShowTech] = useState<Record<string, boolean>>({});
  const [error, setError] = useState<string | null>(null);

  const [themeOpen, setThemeOpen] = useState(false);
  const [modelsOpen, setModelsOpen] = useState(false);
  const [guideOpen, setGuideOpen] = useState(false);
  const [compactMode, setCompactMode] = useState(false);
  const [deviceOpen, setDeviceOpen] = useState(false);
  const [activeModelLabel, setActiveModelLabel] = useState<string | null>(null);
  const [deviceProfile, setDeviceProfile] = useState<Record<string, unknown> | null>(null);
  const [deviceLoading, setDeviceLoading] = useState(false);
  const [autonomy, setAutonomy] = useState<"STRICT" | "GUIDED" | "TRUSTED" | "TURBO">("GUIDED");
  const [freezeOverlay, setFreezeOverlay] = useState<{ active: boolean; command: string }>({
    active: false,
    command: "STOP",
  });

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);
  const abortRef = useRef<boolean>(false);

  const loadConversations = useCallback(async (q = "") => {
    try {
      const list = await api.listConversations(q);
      setConversations(list);
    } catch {
      // keep existing
    }
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      setHealth(await api.health());
    } catch {
      // ignore offline transiently
    }
  }, []);

  const refreshProviderStatus = useCallback(async () => {
    try {
      const res = await api.listProviders();
      const ready =
        res.providers.find(
          (p) => p.enabled && !p.is_local && p.has_key && p.last_status === "connected_working",
        ) ??
        res.providers.find((p) => p.enabled && !p.is_local && p.has_key) ??
        res.providers.find((p) => p.enabled && p.is_local && p.last_status === "connected_working");
      setActiveModelLabel(
        ready ? `${ready.display_name} · ${ready.selected_model}` : null,
      );
    } catch {
      // ignore offline transiently
    }
  }, []);

  useEffect(() => {
    void refreshHealth();
    void refreshProviderStatus();
    void loadConversations();
    void api.getAgentState().then((s) => setAutonomy(s.autonomy_level)).catch(() => {});
  }, [refreshHealth, refreshProviderStatus, loadConversations]);

  useEffect(() => {
    const t = setTimeout(() => {
      void loadConversations(searchQuery);
    }, 180);
    return () => clearTimeout(t);
  }, [searchQuery, loadConversations]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const triggerFreeze = useCallback(
    (command = "STOP") => {
      // 1. IMMEDIATE local halt (never waits for LLM or network!)
      abortRef.current = true;
      setBusy(false);
      setFreezeOverlay({ active: true, command });
      // 2. Notify backend priority interrupt controller
      void api.freezeAgent(command, "User issued STOP command").catch(() => {});
      if (activeTaskId) {
        setActiveTaskId(null);
      }
    },
    [activeTaskId],
  );

  const handleResumeFromFreeze = useCallback(() => {
    setFreezeOverlay({ active: false, command: "STOP" });
    void api.resumeAgent().catch(() => {});
  }, []);

  const cycleAutonomy = async (next: "STRICT" | "GUIDED" | "TRUSTED" | "TURBO") => {
    setAutonomy(next);
    try {
      const res = await api.setAgentAutonomy(next);
      setAutonomy(res.autonomy_level);
    } catch {
      // keep optimistic
    }
  };

  const sendMessage = useCallback(
    async (overrideText?: string) => {
      const text = (overrideText ?? input).trim();
      if (!text) return;
      // Local instant STOP interception for typed messages too!
      if (isLocalStopPhrase(text)) {
        setInput("");
        voice.stopSpeaking();
        triggerFreeze(text);
        return;
      }
      if (busy) return;
      setError(null);
      abortRef.current = false;
      const pendingAttachment = attachment;
      setInput("");
      setAttachment(null);

      const userTempId = `u_${Date.now()}`;
      setMessages((prev) => [
        ...prev,
        {
          id: userTempId,
          role: "user",
          content: text,
          attachment_name: pendingAttachment?.name,
        },
      ]);
      setBusy(true);

      try {
        const res = await api.sendAgentMessage({
          conversation_id: activeConvId,
          message: text,
          attachment_text: pendingAttachment?.text,
          attachment_name: pendingAttachment?.name,
        });
        if (abortRef.current) return;

        if (res.autonomy_level) {
          setAutonomy(res.autonomy_level as "STRICT" | "GUIDED" | "TRUSTED" | "TURBO");
        }
        if (res.frozen) {
          setFreezeOverlay({ active: true, command: text });
        }
        setActiveConvId(res.conversation_id);
        setActiveTaskId(res.status === "WAITING_APPROVAL" ? res.task_id : null);
        setMessages((prev) => [
          ...prev,
          {
            id: res.task_id,
            role: "assistant",
            content: res.assistant_message,
            spoken_summary: res.spoken_summary,
            status: res.status,
            verified: res.verified,
            steps: res.steps,
            approval: res.approval ?? null,
            solution_comparison: res.solution_comparison ?? null,
            suggested_followups: res.suggested_followups,
          },
        ]);
        void loadConversations(searchQuery);
        void refreshHealth();
        if (res.spoken_summary && !res.frozen) {
          voice.speak(res.spoken_summary);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not reach AURA right now.");
      } finally {
        setBusy(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [input, busy, attachment, activeConvId, searchQuery, loadConversations, refreshHealth, triggerFreeze],
  );

  const voice = useVoice(
    (transcript) => {
      void sendMessage(transcript);
    },
    (stopPhrase) => {
      triggerFreeze(stopPhrase);
    },
  );

  // Global Escape kill-switch (closes overlays first, otherwise halts voice/task instantly)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (editingId) return;
      if (guideOpen) {
        setGuideOpen(false);
        return;
      }
      if (modelsOpen) {
        setModelsOpen(false);
        return;
      }
      if (themeOpen) {
        setThemeOpen(false);
        return;
      }
      if (deviceOpen) {
        setDeviceOpen(false);
        return;
      }
      if (freezeOverlay.active) {
        handleResumeFromFreeze();
        return;
      }
      if (busy || voice.isListening || voice.isSpeaking) {
        e.preventDefault();
        voice.stopSpeaking();
        voice.stopListening();
        triggerFreeze("ESC");
        if (activeTaskId) {
          void api.cancelAgentTask(activeTaskId).catch(() => {});
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [
    editingId,
    guideOpen,
    modelsOpen,
    themeOpen,
    deviceOpen,
    freezeOverlay.active,
    busy,
    voice,
    activeTaskId,
    triggerFreeze,
    handleResumeFromFreeze,
  ]);

  const openConversation = async (id: string) => {
    setError(null);
    setMobileDrawer(false);
    try {
      const data = await api.getConversation(id);
      setActiveConvId(id);
      setMessages(
        data.messages.map((m) => ({
          id: String(m.meta?.task_id ?? m.message_id),
          role: m.role,
          content: m.content,
          status: m.meta?.status ? String(m.meta.status) : undefined,
          verified: typeof m.meta?.verified === "boolean" ? m.meta.verified : undefined,
          spoken_summary: m.meta?.spoken_summary ? String(m.meta.spoken_summary) : undefined,
          attachment_name: m.meta?.attachment_name ? String(m.meta.attachment_name) : undefined,
          steps: Array.isArray(m.meta?.steps) ? (m.meta.steps as StepTrace[]) : undefined,
          approval: (m.meta?.approval as ApprovalInfo | null) ?? null,
          solution_comparison: (m.meta?.solution_comparison as SolutionComparison | null) ?? null,
          suggested_followups: Array.isArray(m.meta?.suggested_followups)
            ? (m.meta.suggested_followups as string[])
            : undefined,
        })),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open conversation.");
    }
  };

  const startNewChat = () => {
    voice.stopSpeaking();
    setActiveConvId(null);
    setMessages([]);
    setAttachment(null);
    setError(null);
    setMobileDrawer(false);
  };

  const handleRename = async (id: string) => {
    if (!editTitle.trim()) {
      setEditingId(null);
      return;
    }
    await api.renameConversation(id, editTitle.trim());
    setEditingId(null);
    void loadConversations(searchQuery);
  };

  const handleDelete = async (id: string) => {
    await api.deleteConversation(id);
    if (activeConvId === id) startNewChat();
    void loadConversations(searchQuery);
  };

  const handleApproval = async (taskId: string, approved: boolean) => {
    setBusy(true);
    setError(null);
    if (approved) {
      // Skydive-style: shrink into compact floating HUD while running approved actions
      setCompactMode(true);
    }
    try {
      const res = await api.approveAgentTask(taskId, approved);
      setMessages((prev) => [
        ...prev.map((m) =>
          m.approval?.task_id === taskId
            ? {
                ...m,
                approval: {
                  ...m.approval,
                  status: approved ? (res.verified ? "EXECUTED" : "FAILED") : "REJECTED",
                },
              }
            : m,
        ),
        {
          id: `${res.task_id}_done_${Date.now()}`,
          role: "assistant",
          content: res.assistant_message,
          spoken_summary: res.spoken_summary,
          status: res.status,
          verified: res.verified,
          steps: res.steps,
        },
      ]);
      setActiveTaskId(null);
      if (res.spoken_summary) voice.speak(res.spoken_summary);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process approval.");
    } finally {
      setBusy(false);
    }
  };

  const handleStop = async () => {
    voice.stopSpeaking();
    voice.stopListening();
    triggerFreeze("STOP");
    if (activeTaskId) {
      await api.cancelAgentTask(activeTaskId);
    }
  };

  const handleFileAttach = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    if (file.name.toLowerCase().endsWith(".pdf")) {
      // Upload PDF through backend ingestion so text is extracted cleanly
      try {
        await api.uploadDocument(file);
        setAttachment({
          name: file.name,
          text: `User attached PDF file '${file.name}'. It has been indexed into AURA's local document store.`,
        });
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to attach PDF.");
      }
    } else {
      const text = await file.text();
      setAttachment({ name: file.name, text: text.slice(0, 45000) });
    }
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const openDeviceModal = async () => {
    setDeviceOpen(true);
    setDeviceLoading(true);
    try {
      const data = await api.getDeviceProfile();
      setDeviceProfile(data.profile);
    } finally {
      setDeviceLoading(false);
    }
  };

  const refreshDevice = async () => {
    setDeviceLoading(true);
    try {
      const data = await api.refreshDeviceProfile();
      setDeviceProfile(data.profile);
    } finally {
      setDeviceLoading(false);
    }
  };

  const deleteDevice = async () => {
    await api.deleteDeviceProfile();
    setDeviceProfile(null);
  };

  const orbState: OrbState = voice.isListening
    ? "listening"
    : voice.isSpeaking
      ? "responding"
      : busy
        ? "thinking"
        : messages.length > 0 && messages[messages.length - 1]?.status === "COMPLETED"
          ? "completed"
          : "idle";

  const sidebarContent = (
    <div className="aura-sidebar flex h-full w-72 flex-col">
      {/* Brand + New chat */}
      <div className="flex items-center justify-between border-b border-[var(--aura-border)] px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <div
            className="flex h-8 w-8 items-center justify-center rounded-xl text-white shadow-md"
            style={{
              background:
                "radial-gradient(circle at 30% 25%, rgba(255,255,255,0.85) 0%, var(--p-orb-a) 45%, var(--p-orb-b) 85%, var(--p-orb-c) 100%)",
            }}
          >
            <span className="h-2 w-2 rounded-full bg-white" />
          </div>
          <span className="text-sm font-bold tracking-wider">AURA</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileDrawer(false)}
          aria-label="Close sidebar"
          className="rounded-lg p-1 opacity-75 hover:opacity-100 lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="space-y-2.5 p-3">
        <button
          type="button"
          onClick={startNewChat}
          className="aura-btn-primary flex w-full items-center justify-center gap-2 px-3 py-2 text-xs"
        >
          <Plus className="h-4 w-4" />
          New chat
        </button>

        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--aura-subtle)]" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search chats…"
            className="aura-input w-full py-1.5 pl-8 pr-2.5 text-xs"
          />
        </div>
      </div>

      {/* ChatGPT-style history list */}
      <div className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-2">
        {conversations.length === 0 ? (
          <p className="px-3 py-4 text-center text-[11px] text-[var(--aura-subtle)]">
            No saved chats yet
          </p>
        ) : (
          conversations.map((c) => {
            const active = activeConvId === c.conversation_id;
            const isEditing = editingId === c.conversation_id;
            return (
              <div
                key={c.conversation_id}
                className={`group flex items-center gap-1 rounded-xl px-2.5 py-2 text-xs transition-colors ${
                  active
                    ? "font-semibold shadow-sm"
                    : "aura-nav-idle text-[var(--aura-muted)] hover:bg-[var(--aura-well)] hover:text-[var(--aura-text)]"
                }`}
                style={
                  active
                    ? {
                        background: "linear-gradient(135deg, var(--p-1), var(--p-2))",
                        color: "var(--p-fg)",
                      }
                    : undefined
                }
              >
                {isEditing ? (
                  <input
                    autoFocus
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    onBlur={() => void handleRename(c.conversation_id)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") void handleRename(c.conversation_id);
                      if (e.key === "Escape") setEditingId(null);
                    }}
                    className="aura-input w-full px-2 py-0.5 text-xs"
                  />
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() => void openConversation(c.conversation_id)}
                      className="min-w-0 flex-1 truncate text-left"
                    >
                      {c.title}
                    </button>
                    <button
                      type="button"
                      aria-label="Rename chat"
                      onClick={() => {
                        setEditingId(c.conversation_id);
                        setEditTitle(c.title);
                      }}
                      className="rounded p-1 opacity-0 transition-opacity hover:bg-[var(--aura-surface-2)] group-hover:opacity-100"
                    >
                      <Pencil className="h-3 w-3" />
                    </button>
                    <button
                      type="button"
                      aria-label="Delete chat"
                      onClick={() => void handleDelete(c.conversation_id)}
                      className="rounded p-1 opacity-0 transition-opacity hover:bg-rose-500/15 hover:text-rose-500 group-hover:opacity-100"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </>
                )}
              </div>
            );
          })
        )}
      </div>

      {/* Minimal utility footer */}
      <div className="border-t border-[var(--aura-border)] p-3">
        <div className="flex items-center justify-between gap-1.5">
          <button
            type="button"
            onClick={() => void openDeviceModal()}
            className="aura-btn-secondary flex flex-1 items-center justify-center gap-1.5 px-2.5 py-1.5 text-[11px] font-medium"
          >
            <Laptop className="h-3.5 w-3.5" />
            My Laptop
          </button>
          <button
            type="button"
            onClick={() => setModelsOpen(true)}
            aria-label="Models and API keys"
            title="Models & Keys"
            className="aura-btn-secondary p-1.5"
          >
            <KeyRound className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
          </button>
          <button
            type="button"
            onClick={() => setThemeOpen(true)}
            aria-label="Open Theme Studio"
            title="Theme Studio"
            className="aura-btn-secondary p-1.5"
          >
            <Palette className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
          </button>
          <button
            type="button"
            onClick={() =>
              updateTheme({ appearance: resolvedAppearance === "dark" ? "light" : "dark" })
            }
            aria-label="Toggle appearance"
            title="Light / Dark"
            className="aura-btn-secondary p-1.5"
          >
            {resolvedAppearance === "dark" ? (
              <Sun className="h-3.5 w-3.5" />
            ) : (
              <Moon className="h-3.5 w-3.5" />
            )}
          </button>
        </div>
        <div className="mt-2 flex items-center justify-between px-1 font-mono text-[10px] opacity-75">
          <span>{health?.ollama_reachable ? "● Local AI online" : "○ Local AI offline"}</span>
          <span>Local-only</span>
        </div>
      </div>
    </div>
  );

  return (
    <MotionConfig reducedMotion="user">
      <div className="aura-app-shell relative flex h-screen overflow-hidden">
        <AmbientBackdrop />

        {/* Desktop collapsible sidebar */}
        {!compactMode && sidebarOpen && <aside className="relative z-20 hidden h-full shrink-0 lg:block">{sidebarContent}</aside>}

        {/* Mobile slide-out drawer */}
        {!compactMode && mobileDrawer && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div className="fixed inset-0 bg-black/45 backdrop-blur-sm" onClick={() => setMobileDrawer(false)} />
            <div className="relative z-10 h-full shadow-2xl">{sidebarContent}</div>
          </div>
        )}

        {/* Single Central Chat */}
        {!compactMode && <div className="relative z-10 flex min-w-0 flex-1 flex-col">
          {/* Minimal header */}
          <header className="flex items-center justify-between border-b border-[var(--aura-border)] px-4 py-2.5 backdrop-blur-md">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  if (window.innerWidth < 1024) setMobileDrawer(true);
                  else setSidebarOpen((v) => !v);
                }}
                aria-label="Toggle chat history"
                className="rounded-lg p-1.5 text-[var(--aura-text)] hover:bg-[var(--aura-well)]"
              >
                <Menu className="h-4 w-4" />
              </button>
              <span className="text-sm font-semibold text-[var(--aura-text)]">AURA</span>
              <span className="hidden rounded-full border border-[var(--aura-border)] px-2 py-0.5 text-[10px] text-[var(--aura-muted)] sm:inline-block">
                {voice.isListening
                  ? "Listening…"
                  : voice.isSpeaking
                    ? "Speaking…"
                    : busy
                      ? "Working on it…"
                      : "Ready"}
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              {/* Turbo / Autonomy compact pill */}
              <button
                type="button"
                onClick={() =>
                  void cycleAutonomy(autonomy === "TURBO" ? "GUIDED" : "TURBO")
                }
                title={
                  autonomy === "TURBO"
                    ? "Turbo ON — parallel safe checks (click for Guided)"
                    : "Switch to Turbo parallel execution"
                }
                className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-all ${
                  autonomy === "TURBO"
                    ? "border-amber-400/50 bg-amber-400/15 text-amber-600 dark:text-amber-300 shadow-sm"
                    : "border-[var(--aura-border)] bg-[var(--aura-surface-2)] text-[var(--aura-muted)] hover:text-[var(--aura-text)]"
                }`}
              >
                <Zap className={`h-3 w-3 ${autonomy === "TURBO" ? "fill-current" : ""}`} />
                <span className="hidden sm:inline">{autonomy === "TURBO" ? "Turbo ON" : autonomy.charAt(0) + autonomy.slice(1).toLowerCase()}</span>
              </button>

              {/* Continuous Live Voice toggle */}
              <button
                type="button"
                onClick={voice.toggleContinuousSession}
                title={voice.continuousSession ? "End always-listening voice session" : "Start always-listening voice session"}
                className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-medium transition-all ${
                  voice.continuousSession
                    ? "border-rose-500/50 bg-rose-500/15 text-rose-600 dark:text-rose-300"
                    : "border-[var(--aura-border)] bg-[var(--aura-surface-2)] text-[var(--aura-muted)] hover:text-[var(--aura-text)]"
                }`}
              >
                <Mic className="h-3 w-3" />
                <span className="hidden sm:inline">{voice.continuousSession ? "Live Mic" : "Voice Live"}</span>
              </button>

              {(busy || voice.isSpeaking || voice.isListening) && (
                <button
                  type="button"
                  onClick={() => void handleStop()}
                  title="Stop immediately (or press Esc)"
                  className="inline-flex items-center gap-1 rounded-full border border-rose-500/50 bg-rose-500/15 px-2.5 py-1 text-[11px] font-semibold text-rose-600 dark:text-rose-300"
                >
                  <Square className="h-3 w-3 fill-current" />
                  Stop
                </button>
              )}
              <button
                type="button"
                onClick={() => setVoiceEnabledAndStop(voice)}
                aria-label={voice.voiceEnabled ? "Mute voice replies" : "Enable voice replies"}
                title={voice.voiceEnabled ? "Voice replies ON" : "Voice replies OFF"}
                className="aura-btn-secondary p-1.5"
              >
                {voice.voiceEnabled ? (
                  <Volume2 className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
                ) : (
                  <VolumeX className="h-3.5 w-3.5 opacity-60" />
                )}
              </button>
              <button
                type="button"
                onClick={() => setCompactMode(true)}
                aria-label="Minimize to compact floating HUD"
                title="Minimize to compact floating bar"
                className="aura-btn-secondary p-1.5"
              >
                <Minimize2 className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
              </button>
              <button
                type="button"
                onClick={() => setGuideOpen((v) => !v)}
                aria-label="Commands and quick setup guide"
                title="Commands Guide & API Status"
                className="relative inline-flex items-center gap-1 rounded-full border border-[var(--aura-border)] bg-[var(--aura-surface-2)] px-2.5 py-1 text-[11px] font-medium text-[var(--aura-text)] hover:border-[var(--p-1)]"
              >
                <HelpCircle className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
                <span className="hidden sm:inline">Guide</span>
                <span
                  aria-hidden="true"
                  className={`h-1.5 w-1.5 rounded-full ${
                    activeModelLabel || health?.ollama_reachable
                      ? "bg-emerald-500"
                      : "bg-amber-500"
                  }`}
                />
              </button>
              <button
                type="button"
                onClick={() => setModelsOpen(true)}
                aria-label="Models and API keys"
                title="Models & Keys"
                className="aura-btn-secondary p-1.5 lg:hidden"
              >
                <KeyRound className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
              </button>
              <button
                type="button"
                onClick={() => setThemeOpen(true)}
                aria-label="Open Theme Studio"
                className="aura-btn-secondary p-1.5 lg:hidden"
              >
                <Palette className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
              </button>
            </div>
          </header>

          {/* Messages area */}
          <main className="flex-1 overflow-y-auto px-4 py-6 sm:px-6">
            <div className="mx-auto flex min-h-full max-w-3xl flex-col">
              {messages.length === 0 ? (
                <div className="my-auto flex flex-col items-center space-y-6 py-8 text-center">
                  <AuraOrb state={orbState} size="lg" />
                  <div className="space-y-2">
                    <h1 className="aura-heading text-3xl sm:text-4xl">
                      {getGreeting()}.{" "}
                      <span className="aura-gradient-text">What can I do for you?</span>
                    </h1>
                    <p className="mx-auto max-w-md text-sm text-[var(--aura-muted)]">
                      Talk or type naturally. I can check your laptop, fix problems with permission,
                      manage files, verify facts, and read your screen.
                    </p>
                  </div>

                  <div className="grid w-full max-w-xl gap-2.5 sm:grid-cols-2">
                    {STARTERS.map((s) => (
                      <button
                        key={s}
                        type="button"
                        onClick={() => void sendMessage(s)}
                        className="aura-panel aura-panel-interactive px-4 py-3 text-left text-xs font-medium text-[var(--aura-text)]"
                      >
                        {s}
                      </button>
                    ))}
                  </div>

                  {!activeModelLabel && !health?.ollama_reachable && (
                    <button
                      type="button"
                      onClick={() => setModelsOpen(true)}
                      className="aura-well inline-flex items-center gap-2 rounded-full border border-[var(--aura-border)] px-3.5 py-1.5 text-[11px] text-[var(--aura-muted)] transition-colors hover:border-[var(--p-1)] hover:text-[var(--aura-text)]"
                    >
                      <KeyRound className="h-3.5 w-3.5 text-amber-500" />
                      Add your API key once to unlock expert AI reasoning
                    </button>
                  )}
                </div>
              ) : (
                <div className="space-y-5 pb-4">
                  {messages.map((m) => {
                    const isUser = m.role === "user";
                    const stepsOpen = !!expandedSteps[m.id];
                    const techOpen = !!showTech[m.id];
                    return (
                      <motion.div
                        key={m.id}
                        initial={{ opacity: 0, y: 8 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.2 }}
                        className={`flex ${isUser ? "justify-end" : "justify-start"}`}
                      >
                        <div
                          className={`min-w-0 max-w-[92%] space-y-2.5 text-sm sm:max-w-[84%] ${
                            isUser
                              ? "rounded-2xl px-4 py-3 shadow-sm"
                              : "aura-panel w-full px-4 py-3.5"
                          }`}
                          style={
                            isUser
                              ? {
                                  background: "linear-gradient(135deg, var(--p-1), var(--p-2))",
                                  color: "var(--p-fg)",
                                }
                              : undefined
                          }
                        >
                          {m.attachment_name && (
                            <div className="inline-flex items-center gap-1.5 rounded-lg bg-black/15 px-2.5 py-1 text-[11px]">
                              <Paperclip className="h-3 w-3" />
                              {m.attachment_name}
                            </div>
                          )}

                          {isUser ? (
                            <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                          ) : (
                            <div className="space-y-1 text-[var(--aura-text)]">{renderRichText(m.content)}</div>
                          )}

                          {/* Inline solution comparison matrix */}
                          {!isUser && m.solution_comparison && m.solution_comparison.options.length > 0 && (
                            <div className="aura-well space-y-2 p-3 text-xs">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-semibold text-[var(--aura-text)]">
                                  Comparing options
                                </span>
                                <span className="text-[10px] text-[var(--aura-subtle)]">
                                  {m.solution_comparison.recommendation_note}
                                </span>
                              </div>
                              <div className="grid gap-2 sm:grid-cols-2">
                                {m.solution_comparison.options.map((opt) => (
                                  <div
                                    key={opt.option_id}
                                    className={`rounded-xl border p-2.5 ${
                                      opt.recommended
                                        ? "border-[var(--p-1)] bg-[var(--p-soft)]"
                                        : "border-[var(--aura-border)] bg-[var(--aura-surface)]"
                                    }`}
                                  >
                                    <div className="flex items-center justify-between gap-1">
                                      <span className="font-semibold text-[var(--aura-text)]">
                                        {opt.title}
                                      </span>
                                      {opt.recommended && (
                                        <span className="aura-badge aura-badge-ok shrink-0 px-1.5 py-px text-[9px] font-semibold">
                                          Best
                                        </span>
                                      )}
                                    </div>
                                    <p className="mt-1 text-[11px] text-[var(--aura-muted)]">
                                      {opt.expected_impact}
                                    </p>
                                    <p className="mt-1 font-mono text-[10px] text-[var(--aura-subtle)]">
                                      Risk: {opt.risk} · {opt.reversible ? "Reversible" : "Check backup"} · {opt.effort_time} · {opt.cost}
                                    </p>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Inline approval card */}
                          {m.approval && (
                            <div className="aura-well space-y-2.5 p-3.5 text-xs">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--aura-text)]">
                                  <ShieldCheck className="h-4 w-4" style={{ color: "var(--p-1)" }} />
                                  {m.approval.title}
                                </span>
                                <span
                                  className={`aura-badge px-2 py-0.5 font-mono text-[10px] ${
                                    m.approval.status === "EXECUTED"
                                      ? "aura-badge-ok"
                                      : m.approval.status === "PENDING"
                                        ? "aura-badge-warn"
                                        : "aura-badge-neu"
                                  }`}
                                >
                                  {m.approval.status}
                                </span>
                              </div>
                              <p className="text-[var(--aura-muted)]">
                                <strong className="text-[var(--aura-text)]">What will change:</strong>{" "}
                                {m.approval.what_will_change}
                              </p>
                              <p className="text-[var(--aura-muted)]">
                                <strong className="text-[var(--aura-text)]">Possible impact:</strong>{" "}
                                {m.approval.possible_consequences}{" "}
                                <span>
                                  ({m.approval.reversible ? "Reversible" : "May not be reversible"}.)
                                </span>
                              </p>

                              {m.approval.status === "PENDING" && (
                                <div className="flex flex-wrap gap-2 pt-1">
                                  <button
                                    type="button"
                                    disabled={busy}
                                    onClick={() => void handleApproval(m.approval!.task_id, true)}
                                    className="aura-btn-primary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs"
                                  >
                                    <Check className="h-3.5 w-3.5" />
                                    Approve &amp; Run
                                  </button>
                                  <button
                                    type="button"
                                    disabled={busy}
                                    onClick={() => void handleApproval(m.approval!.task_id, false)}
                                    className="aura-btn-secondary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs"
                                  >
                                    <XCircle className="h-3.5 w-3.5" />
                                    Cancel
                                  </button>
                                </div>
                              )}
                            </div>
                          )}

                          {/* Friendly collapsible steps */}
                          {!isUser && m.steps && m.steps.length > 0 && (
                            <div className="border-t border-[var(--aura-border)] pt-2">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <button
                                  type="button"
                                  onClick={() =>
                                    setExpandedSteps((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                                  }
                                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--aura-muted)] hover:text-[var(--aura-text)]"
                                >
                                  {stepsOpen ? (
                                    <ChevronDown className="h-3.5 w-3.5" />
                                  ) : (
                                    <ChevronRight className="h-3.5 w-3.5" />
                                  )}
                                  What I checked ({m.steps.length})
                                </button>
                                {m.verified && m.status === "COMPLETED" && (
                                  <span className="aura-badge aura-badge-ok inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-medium">
                                    <CheckCircle2 className="h-3 w-3" />
                                    Verified
                                  </span>
                                )}
                                {m.status === "PARTIALLY_RESOLVED" && (
                                  <span className="aura-badge aura-badge-warn px-2 py-0.5 text-[10px] font-medium">
                                    Partially resolved — check needed
                                  </span>
                                )}
                                {m.status === "ACTION_COMPLETED" && (
                                  <span className="aura-badge aura-badge-neu px-2 py-0.5 text-[10px] font-medium">
                                    Action completed
                                  </span>
                                )}
                                {m.status === "FAILED" && (
                                  <span className="aura-badge aura-badge-err px-2 py-0.5 text-[10px] font-medium">
                                    Could not complete
                                  </span>
                                )}
                              </div>

                              {stepsOpen && (
                                <div className="mt-2 space-y-1.5 text-xs">
                                  {m.steps.map((st) => (
                                    <div key={st.step_id} className="aura-well px-2.5 py-1.5">
                                      <div className="flex items-center justify-between gap-2">
                                        <span className="flex min-w-0 items-center gap-1.5 text-[var(--aura-text)]">
                                          <span
                                            className={`inline-block h-1.5 w-1.5 shrink-0 rounded-full ${
                                              st.status === "DONE"
                                                ? "bg-emerald-500"
                                                : st.status === "FAILED"
                                                  ? "bg-rose-500"
                                                  : st.status === "WAITING_APPROVAL"
                                                    ? "bg-amber-500"
                                                    : "bg-[var(--aura-subtle)]"
                                            }`}
                                          />
                                          <span className="truncate">{st.friendly_label}</span>
                                        </span>
                                        <span className="shrink-0 whitespace-nowrap font-mono text-[10px] text-[var(--aura-subtle)]">
                                          {st.status === "WAITING_APPROVAL"
                                            ? "Waiting"
                                            : `${st.duration_ms.toFixed(0)} ms`}
                                        </span>
                                      </div>
                                      {st.reason && (
                                        <p className="mt-0.5 pl-3 text-[10px] text-[var(--aura-subtle)]">
                                          {st.reason}
                                        </p>
                                      )}
                                      {techOpen && (
                                        <pre className="mt-1.5 max-h-40 overflow-auto rounded bg-black/10 p-2 font-mono text-[10px]">
                                          {JSON.stringify(st.technical, null, 2)}
                                        </pre>
                                      )}
                                    </div>
                                  ))}
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setShowTech((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                                    }
                                    className="text-[10px] underline text-[var(--aura-subtle)]"
                                  >
                                    {techOpen ? "Hide technical details" : "Show technical details"}
                                  </button>
                                </div>
                              )}
                            </div>
                          )}

                          {/* Follow-up suggestions */}
                          {!isUser && m.suggested_followups && m.suggested_followups.length > 0 && (
                            <div className="flex flex-wrap gap-1.5 pt-1">
                              {m.suggested_followups.map((f) => (
                                <button
                                  key={f}
                                  type="button"
                                  onClick={() => void sendMessage(f)}
                                  className="aura-btn-secondary px-2.5 py-1 text-[11px]"
                                >
                                  {f}
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      </motion.div>
                    );
                  })}

                  {busy && (
                    <div className="flex items-center gap-3 px-1 text-xs text-[var(--aura-muted)]">
                      <AuraOrb state="thinking" size="sm" />
                      <span>Investigating and running checks…</span>
                    </div>
                  )}
                  <div ref={endRef} />
                </div>
              )}
            </div>
          </main>

          {/* Error & Voice notice */}
          {(error || voice.voiceError) && (
            <div className="mx-auto mb-2 w-full max-w-3xl px-4">
              <div
                role="alert"
                className="aura-badge-err flex items-center justify-between gap-2 rounded-xl border px-3.5 py-2 text-xs"
              >
                <span>{error || voice.voiceError}</span>
                <button
                  type="button"
                  onClick={() => {
                    setError(null);
                    voice.setVoiceError(null);
                  }}
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* Single Composer with Voice + Attach + Stop */}
          <div className="px-4 pb-4 pt-1 sm:px-6">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void sendMessage();
              }}
              className="aura-panel mx-auto flex max-w-3xl flex-col gap-2 p-2.5"
            >
              {attachment && (
                <div className="aura-well flex items-center justify-between px-3 py-1.5 text-xs">
                  <span className="inline-flex items-center gap-1.5 truncate text-[var(--aura-text)]">
                    <Paperclip className="h-3.5 w-3.5" />
                    Attached: {attachment.name}
                  </span>
                  <button type="button" onClick={() => setAttachment(null)} aria-label="Remove attachment">
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}

              <div className="flex items-end gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt,.md,.markdown,.pdf"
                  className="hidden"
                  onChange={(e) => void handleFileAttach(e.target.files?.[0])}
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  aria-label="Attach file"
                  title="Attach a document"
                  className="aura-btn-secondary shrink-0 p-2.5"
                >
                  <Paperclip className="h-4 w-4" />
                </button>

                <textarea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      void sendMessage();
                    }
                  }}
                  rows={1}
                  placeholder={voice.isListening ? "Listening… speak now" : "Ask AURA anything…"}
                  className="max-h-36 min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2.5 text-sm leading-snug text-[var(--aura-text)] placeholder:text-[var(--aura-subtle)] focus:outline-none"
                />

                <button
                  type="button"
                  onClick={voice.toggleListening}
                  aria-label={voice.isListening ? "Stop listening" : "Start voice input"}
                  title={voice.isListening ? "Listening — tap to stop" : "Talk to AURA"}
                  className={`shrink-0 rounded-xl p-2.5 transition-all ${
                    voice.isListening
                      ? "bg-rose-500 text-white shadow-lg"
                      : "aura-btn-secondary"
                  }`}
                >
                  {voice.isListening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                </button>

                {busy ? (
                  <button
                    type="button"
                    onClick={() => void handleStop()}
                    aria-label="Stop task"
                    className="inline-flex shrink-0 items-center justify-center rounded-xl bg-rose-500 p-2.5 text-white shadow hover:bg-rose-400"
                  >
                    <Square className="h-4 w-4 fill-current" />
                  </button>
                ) : (
                  <button
                    type="submit"
                    disabled={!input.trim()}
                    aria-label="Send message"
                    className="aura-btn-primary shrink-0 p-2.5 disabled:opacity-45"
                  >
                    <Send className="h-4 w-4" />
                  </button>
                )}
              </div>
            </form>
            <p className="mt-1.5 text-center text-[10px] text-[var(--aura-subtle)]">
              AURA asks permission before changing files or apps. Verifies results before claiming done.
            </p>
          </div>
        </div>}

        {/* Skydive-style Compact Floating HUD (minimized mode so user can keep commanding) */}
        <AnimatePresence>
          {compactMode && (
            <motion.div
              initial={{ opacity: 0, y: 18, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 18, scale: 0.96 }}
              transition={{ duration: 0.2 }}
              className="fixed bottom-4 right-4 z-40 w-[calc(100vw-2rem)] max-w-md"
            >
              <div className="aura-panel space-y-2.5 p-3 shadow-2xl">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-2">
                    <AuraOrb state={orbState} size="sm" />
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="text-xs font-bold tracking-wider text-[var(--aura-text)]">
                          AURA
                        </span>
                        <span className="rounded-full border border-[var(--aura-border)] px-1.5 py-px text-[9px] text-[var(--aura-muted)]">
                          {voice.isListening
                            ? "Listening…"
                            : voice.isSpeaking
                              ? "Speaking…"
                              : busy
                                ? "Working…"
                                : "Ready"}
                        </span>
                      </div>
                      <p className="truncate text-[11px] text-[var(--aura-muted)]">
                        {messages.length > 0
                          ? messages[messages.length - 1].content.replace(/[#*`]/g, "").slice(0, 90)
                          : "Compact mode — give your next command."}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    {(busy || voice.isSpeaking || voice.isListening) && (
                      <button
                        type="button"
                        onClick={() => void handleStop()}
                        aria-label="Stop task"
                        title="Stop (Esc)"
                        className="rounded-lg bg-rose-500 p-1.5 text-white hover:bg-rose-400"
                      >
                        <Square className="h-3 w-3 fill-current" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setCompactMode(false)}
                      aria-label="Expand full chat"
                      title="Expand full chat"
                      className="aura-btn-secondary p-1.5"
                    >
                      <Maximize2 className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
                    </button>
                  </div>
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void sendMessage();
                  }}
                  className="flex items-center gap-1.5"
                >
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder={voice.isListening ? "Listening…" : "Next command…"}
                    className="aura-input min-w-0 flex-1 px-2.5 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={voice.toggleListening}
                    aria-label={voice.isListening ? "Stop listening" : "Talk to AURA"}
                    className={`shrink-0 rounded-lg p-1.5 ${
                      voice.isListening ? "bg-rose-500 text-white" : "aura-btn-secondary"
                    }`}
                  >
                    {voice.isListening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                  </button>
                  <button
                    type="submit"
                    disabled={busy || !input.trim()}
                    aria-label="Send command"
                    className="aura-btn-primary shrink-0 p-1.5 disabled:opacity-45"
                  >
                    <Send className="h-3.5 w-3.5" />
                  </button>
                </form>
                <p className="text-[10px] text-[var(--aura-subtle)]">
                  Browser mini-HUD — click Expand anytime, or press Esc to stop.
                </p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Interactive 1.0s Freeze Overlay */}
        <AnimatePresence>
          {freezeOverlay.active && (
            <FreezeOverlay
              commandLabel={freezeOverlay.command}
              onResume={handleResumeFromFreeze}
              onDismiss={() => setFreezeOverlay({ active: false, command: "STOP" })}
            />
          )}
        </AnimatePresence>

        {/* Commands & Quick Setup Guide (top-right popover) */}
        <AnimatePresence>
          {guideOpen && (
            <CommandsGuideModal
              activeModelLabel={
                activeModelLabel ??
                (health?.ollama_reachable ? "Local AI (Ollama)" : null)
              }
              onClose={() => setGuideOpen(false)}
              onRunCommand={(cmd) => void sendMessage(cmd)}
              onOpenModels={() => setModelsOpen(true)}
            />
          )}
        </AnimatePresence>

        {/* Theme Studio Modal (keeps ALL 8 styles × 3 appearances × 10 palettes!) */}
        <AnimatePresence>
          {modelsOpen && (
            <ModelsKeysModal
              onClose={() => setModelsOpen(false)}
              onProvidersChanged={() => void refreshProviderStatus()}
            />
          )}
        </AnimatePresence>

        <AnimatePresence>
          {themeOpen && (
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
                className="aura-panel relative max-h-[90vh] w-full max-w-5xl overflow-y-auto p-6"
              >
                <button
                  type="button"
                  onClick={() => setThemeOpen(false)}
                  aria-label="Close Theme Studio"
                  className="aura-btn-secondary sticky top-0 float-right z-10 p-1.5"
                >
                  <X className="h-4 w-4" />
                </button>
                <ThemeStudioView />
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Learned Device Profile Modal (user-controlled view/refresh/delete) */}
        <AnimatePresence>
          {deviceOpen && (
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
                className="aura-panel w-full max-w-lg space-y-4 p-6"
              >
                <div className="flex items-center justify-between">
                  <h2 className="aura-heading text-lg text-[var(--aura-text)]">My Laptop Profile</h2>
                  <button type="button" onClick={() => setDeviceOpen(false)} className="aura-btn-secondary p-1.5">
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <p className="text-xs text-[var(--aura-muted)]">
                  Stored strictly on your laptop so AURA understands your hardware without asking
                  every time. You can refresh or delete it anytime.
                </p>
                {deviceLoading ? (
                  <p className="text-xs text-[var(--aura-muted)]">Reading laptop configuration…</p>
                ) : !deviceProfile ? (
                  <p className="aura-well p-4 text-xs text-[var(--aura-muted)]">
                    No laptop profile stored yet. Click Refresh to let AURA learn your specs.
                  </p>
                ) : (
                  <pre className="aura-well max-h-64 overflow-auto p-3 font-mono text-[11px] text-[var(--aura-text)]">
                    {JSON.stringify(deviceProfile, null, 2)}
                  </pre>
                )}
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={deviceLoading}
                    onClick={() => void refreshDevice()}
                    className="aura-btn-primary inline-flex items-center gap-1.5 px-3.5 py-2 text-xs"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Refresh specs
                  </button>
                  {deviceProfile && (
                    <button
                      type="button"
                      onClick={() => void deleteDevice()}
                      className="aura-btn-secondary inline-flex items-center gap-1.5 px-3.5 py-2 text-xs text-rose-500"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete profile
                    </button>
                  )}
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
}

function setVoiceEnabledAndStop(voice: ReturnType<typeof useVoice>) {
  if (voice.voiceEnabled) {
    voice.stopSpeaking();
    voice.setVoiceEnabled(false);
  } else {
    voice.setVoiceEnabled(true);
  }
}

export default App;
