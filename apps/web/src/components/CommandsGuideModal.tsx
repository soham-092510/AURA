import { motion } from "framer-motion";
import {
  CheckCircle2,
  FolderSearch,
  HelpCircle,
  KeyRound,
  Mic,
  Monitor,
  ShieldCheck,
  Square,
  Stethoscope,
  X,
} from "lucide-react";

interface Props {
  activeModelLabel: string | null;
  onClose: () => void;
  onRunCommand: (cmd: string) => void;
  onOpenModels: () => void;
}

const COMMAND_GROUPS = [
  {
    title: "Diagnose & Fix Laptop Issues",
    icon: Stethoscope,
    items: [
      "My laptop is slow. Find out why.",
      "My camera isn't working. Diagnose it.",
      "Check my Wi-Fi adapter details",
      "Who supplies my internet?",
    ],
  },
  {
    title: "See & Control Entire Screen",
    icon: Monitor,
    items: [
      "Analyze my entire screen",
      "What window is open right now?",
      "List buttons in the active window",
    ],
  },
  {
    title: "Files & Safety Checks",
    icon: FolderSearch,
    items: [
      "Show files in my Downloads folder",
      "What are my laptop specs?",
    ],
  },
  {
    title: "Voice & Instant Stop",
    icon: Mic,
    items: [
      "Click the mic to talk, or Voice Live for hands-free",
      "Say \"stop\", \"wait\", or \"freeze\" anytime",
    ],
  },
];

export function CommandsGuideModal({
  activeModelLabel,
  onClose,
  onRunCommand,
  onOpenModels,
}: Props) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.16 }}
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-start justify-end bg-black/40 p-3 pt-14 backdrop-blur-xs sm:p-4 sm:pt-16"
    >
      <motion.div
        role="dialog"
        aria-modal="true"
        aria-label="AURA Commands and Quick Setup Guide"
        initial={{ opacity: 0, y: -8, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: -8, scale: 0.98 }}
        transition={{ duration: 0.18 }}
        onClick={(e) => e.stopPropagation()}
        className="aura-panel flex max-h-[82vh] w-full max-w-md flex-col overflow-hidden shadow-2xl"
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-3 border-b border-[var(--aura-border)] px-4 py-3">
          <div className="flex items-center gap-2">
            <HelpCircle className="h-4 w-4 shrink-0" style={{ color: "var(--p-1)" }} />
            <h2 className="aura-heading text-sm font-semibold text-[var(--aura-text)]">
              Commands &amp; Quick Guide
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close guide"
            className="aura-btn-secondary p-1"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>

        {/* Scrollable body */}
        <div className="flex-1 space-y-3.5 overflow-y-auto p-4 text-xs">
          {/* One-time API key status */}
          <div className="aura-well flex items-center justify-between gap-3 rounded-xl border border-[var(--aura-border)] p-3">
            <div className="min-w-0">
              <div className="flex items-center gap-1.5 font-semibold text-[var(--aura-text)]">
                {activeModelLabel ? (
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-500" />
                ) : (
                  <KeyRound className="h-3.5 w-3.5 shrink-0 text-amber-500" />
                )}
                <span className="truncate">
                  {activeModelLabel ? "AI Ready (Saved once)" : "One-time AI Setup"}
                </span>
              </div>
              <p className="mt-0.5 truncate text-[11px] text-[var(--aura-muted)]">
                {activeModelLabel
                  ? activeModelLabel
                  : "Paste your API key once — remembered securely."}
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                onClose();
                onOpenModels();
              }}
              className="aura-btn-primary shrink-0 px-2.5 py-1.5 text-[11px]"
            >
              {activeModelLabel ? "Models" : "Add Key"}
            </button>
          </div>

          {/* Instant Stop card */}
          <div className="aura-well flex items-start gap-2.5 rounded-xl border border-[var(--aura-border)] p-3">
            <Square className="mt-0.5 h-3.5 w-3.5 shrink-0 fill-rose-500 text-rose-500" />
            <div className="space-y-0.5 text-[11px] text-[var(--aura-muted)]">
              <p className="font-semibold text-[var(--aura-text)]">How to stop AURA immediately</p>
              <p>
                Press{" "}
                <kbd className="rounded border border-[var(--aura-border)] bg-[var(--aura-surface)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--aura-text)]">
                  Esc
                </kbd>{" "}
                anywhere, click the red <strong>Stop</strong> button, or say{" "}
                <strong>&ldquo;stop&rdquo;</strong>.
              </p>
            </div>
          </div>

          {/* Clickable example commands */}
          {COMMAND_GROUPS.map((group) => {
            const Icon = group.icon;
            const isInfoOnly = group.title === "Voice & Instant Stop";
            return (
              <div key={group.title} className="space-y-1.5">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[var(--aura-muted)]">
                  <Icon className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />
                  <span>{group.title}</span>
                </div>
                <div className="space-y-1">
                  {group.items.map((item) =>
                    isInfoOnly ? (
                      <div
                        key={item}
                        className="aura-well rounded-lg px-2.5 py-1.5 text-[11px] text-[var(--aura-muted)]"
                      >
                        {item}
                      </div>
                    ) : (
                      <button
                        key={item}
                        type="button"
                        onClick={() => {
                          onClose();
                          onRunCommand(item);
                        }}
                        className="aura-well flex w-full items-center justify-between rounded-lg border border-transparent px-2.5 py-1.5 text-left text-[11px] text-[var(--aura-text)] transition-colors hover:border-[var(--p-1)]"
                      >
                        <span>{item}</span>
                        <span className="ml-2 shrink-0 text-[10px] text-[var(--aura-subtle)]">
                          Run
                        </span>
                      </button>
                    ),
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Safety footer */}
        <div className="flex items-center gap-2 border-t border-[var(--aura-border)] bg-[var(--aura-well)] px-4 py-2.5 text-[10px] text-[var(--aura-muted)]">
          <ShieldCheck className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--p-1)" }} />
          <span>
            Read-only checks run freely. Changes always ask permission first. Diagnostic tools work
            even without an API key.
          </span>
        </div>
      </motion.div>
    </motion.div>
  );
}
