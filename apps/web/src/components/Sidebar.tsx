import { motion } from "framer-motion";
import {
  BarChart3,
  Bug,
  Compass,
  Cpu,
  FileText,
  Gauge,
  History,
  Home,
  MessageSquare,
  Moon,
  Palette,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  X,
} from "lucide-react";
import { useTheme } from "../theme/ThemeProvider";
import type { HealthResponse } from "../types";

export type NavTab =
  | "dashboard"
  | "verify"
  | "diagnostics"
  | "audit"
  | "machina"
  | "chat"
  | "documents"
  | "taxonomy"
  | "benchmarks"
  | "history"
  | "themes"
  | "settings";

interface SidebarProps {
  active: NavTab;
  onSelect: (tab: NavTab) => void;
  health: HealthResponse | null;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const ITEMS: { id: NavTab; label: string; desc: string; icon: typeof ShieldCheck }[] = [
  { id: "dashboard", label: "Home", desc: "Command center", icon: Home },
  { id: "verify", label: "Verify", desc: "Claim & evidence audit", icon: ShieldCheck },
  { id: "diagnostics", label: "Diagnostics", desc: "Windows camera & health", icon: Cpu },
  { id: "chat", label: "Assistant", desc: "Local model chat", icon: MessageSquare },
  { id: "audit", label: "Code & Agent", desc: "AST, trace & injection", icon: Bug },
  { id: "machina", label: "MACHINA", desc: "Sensor drift & anomaly", icon: Gauge },
  { id: "documents", label: "Evidence Docs", desc: "TXT, MD & PDF store", icon: FileText },
  { id: "taxonomy", label: "Taxonomy", desc: "32 domains & classifier", icon: Compass },
  { id: "benchmarks", label: "Benchmarks", desc: "Seed eval (40 / 500)", icon: BarChart3 },
  { id: "history", label: "Reports", desc: "Verification log", icon: History },
  { id: "themes", label: "Theme Studio", desc: "8 styles · 10 palettes", icon: Palette },
  { id: "settings", label: "Models & Privacy", desc: "Status & audit", icon: SlidersHorizontal },
];

export function Sidebar({ active, onSelect, health, mobileOpen, onCloseMobile }: SidebarProps) {
  const { resolvedAppearance, theme, updateTheme } = useTheme();
  const ollamaUp = health?.ollama_reachable ?? false;

  const content = (
    <div className="aura-sidebar flex h-full w-64 flex-col">
      {/* Brand header */}
      <div className="flex items-center justify-between border-b border-[var(--aura-border)] px-4 py-4">
        <button
          type="button"
          onClick={() => {
            onSelect("dashboard");
            onCloseMobile();
          }}
          className="flex items-center gap-2.5 text-left"
        >
          <div
            className="flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-md"
            style={{
              background:
                "radial-gradient(circle at 30% 25%, rgba(255,255,255,0.8) 0%, var(--p-orb-a) 45%, var(--p-orb-b) 85%, var(--p-orb-c) 100%)",
            }}
          >
            <span className="h-2.5 w-2.5 rounded-full bg-white/95 shadow" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <span className="text-sm font-bold tracking-wider">AURA</span>
              <span className="rounded-md border border-[var(--aura-border)] px-1.5 py-px font-mono text-[10px] opacity-75">
                v{health?.version ?? "0.1"}
              </span>
            </div>
            <p className="text-[11px] opacity-65">AI Reliability OS</p>
          </div>
        </button>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() =>
              updateTheme({ appearance: resolvedAppearance === "dark" ? "light" : "dark" })
            }
            aria-label="Toggle light/dark appearance"
            className="rounded-lg border border-[var(--aura-border)] bg-[var(--aura-surface-2)] p-1.5 text-[var(--aura-text)] transition-transform hover:scale-105"
          >
            {resolvedAppearance === "dark" ? (
              <Sun className="h-3.5 w-3.5" />
            ) : (
              <Moon className="h-3.5 w-3.5" />
            )}
          </button>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation"
            className="rounded-md p-1 opacity-75 hover:opacity-100 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-0.5 overflow-y-auto p-2.5" aria-label="Primary navigation">
        {ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = active === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelect(item.id);
                onCloseMobile();
              }}
              className={`relative flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left transition-colors ${
                isActive ? "font-semibold" : "aura-nav-idle text-[var(--aura-muted)] hover:bg-[var(--aura-well)] hover:text-[var(--aura-text)]"
              }`}
              style={isActive ? { color: "var(--p-fg)" } : undefined}
            >
              {isActive && (
                <motion.span
                  layoutId="aura-active-nav"
                  transition={{ type: "spring", stiffness: 440, damping: 34 }}
                  className="absolute inset-0 shadow-sm"
                  style={{
                    borderRadius: "var(--aura-radius-sm)",
                    background: "linear-gradient(135deg, var(--p-1), var(--p-2))",
                  }}
                />
              )}
              <Icon className="relative h-4 w-4 shrink-0" />
              <span className="relative min-w-0">
                <span className="block truncate text-xs font-medium">{item.label}</span>
                <span
                  className={`block truncate text-[10px] ${
                    isActive ? "opacity-85" : "opacity-65"
                  }`}
                >
                  {item.desc}
                </span>
              </span>
            </button>
          );
        })}
      </nav>

      {/* Live status card */}
      <div className="border-t border-[var(--aura-border)] p-3 text-xs">
        <div className="aura-well space-y-1.5 p-2.5">
          <div className="flex items-center justify-between">
            <span className="text-[var(--aura-muted)]">Local Ollama</span>
            <span
              className={`inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold ${
                ollamaUp ? "text-emerald-600 dark:text-emerald-300" : "text-amber-600 dark:text-amber-300"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${ollamaUp ? "bg-emerald-500" : "bg-amber-500"}`}
              />
              {ollamaUp ? "Online" : "Offline"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[var(--aura-muted)]">Style</span>
            <span className="font-mono text-[10px] capitalize text-[var(--aura-text)]">
              {theme.style}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[var(--aura-muted)]">Privacy</span>
            <span className="font-mono text-[10px]" style={{ color: "var(--p-1)" }}>
              {health?.cloud_allowed ? "Hybrid" : "Local-only"}
            </span>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="relative z-20 hidden h-full shrink-0 lg:block">{content}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/45 backdrop-blur-sm" onClick={onCloseMobile} />
          <div className="relative z-10 h-full shadow-2xl">{content}</div>
        </div>
      )}
    </>
  );
}
