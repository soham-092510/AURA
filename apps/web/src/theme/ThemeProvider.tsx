import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type AppearanceMode = "light" | "dark" | "system";
export type ResolvedAppearance = "light" | "dark";

export type DesignStyle =
  | "glassmorphism"
  | "claymorphism"
  | "neumorphism"
  | "brutalism"
  | "bento"
  | "skeuomorphism"
  | "liquid-glass"
  | "spatial";

export type ColorPalette =
  | "aurora"
  | "ocean"
  | "sunset"
  | "lavender"
  | "emerald"
  | "monochrome"
  | "midnight"
  | "rosegold"
  | "arctic"
  | "cyberpunk";

export type MotionIntensity = "calm" | "balanced" | "expressive";
export type DensityMode = "comfortable" | "compact";

export interface ThemeConfig {
  appearance: AppearanceMode;
  style: DesignStyle;
  palette: ColorPalette;
  customAccent: string; // "" means use palette default
  motion: MotionIntensity;
  bgEffects: boolean;
  density: DensityMode;
}

export const DEFAULT_THEME: ThemeConfig = {
  appearance: "light",
  style: "glassmorphism",
  palette: "aurora",
  customAccent: "",
  motion: "balanced",
  bgEffects: true,
  density: "comfortable",
};

export const DESIGN_STYLES: { id: DesignStyle; name: string; tagline: string }[] = [
  { id: "glassmorphism", name: "Glassmorphism", tagline: "Frosted translucent sheets & luminous edges" },
  { id: "liquid-glass", name: "Liquid Glass", tagline: "Iridescent refraction & soft sheen depth" },
  { id: "claymorphism", name: "Claymorphism", tagline: "Soft puffed 3D pastel tactile surfaces" },
  { id: "bento", name: "Bento Grid", tagline: "Crisp asymmetric colourful dashboard tiles" },
  { id: "spatial", name: "Spatial UI", tagline: "Layered perspective depth & horizon grid" },
  { id: "neumorphism", name: "Neumorphism", tagline: "Dual-shadow embossed minimalist forms" },
  { id: "brutalism", name: "Brutalism", tagline: "Bold editorial grid & hard offset borders" },
  { id: "skeuomorphism", name: "Skeuomorphism", tagline: "Brushed anodized metal & hardware feel" },
];

export const COLOR_PALETTES: {
  id: ColorPalette;
  name: string;
  swatches: [string, string, string];
}[] = [
  { id: "aurora", name: "Aurora", swatches: ["#7c3aed", "#06b6d4", "#ec4899"] },
  { id: "ocean", name: "Ocean", swatches: ["#0284c7", "#14b8a6", "#6366f1"] },
  { id: "sunset", name: "Sunset", swatches: ["#f97316", "#f43f5e", "#eab308"] },
  { id: "lavender", name: "Lavender", swatches: ["#8b5cf6", "#c084fc", "#38bdf8"] },
  { id: "emerald", name: "Emerald", swatches: ["#10b981", "#06b6d4", "#84cc16"] },
  { id: "rosegold", name: "Rose Gold", swatches: ["#e11d74", "#f59e0b", "#fb7185"] },
  { id: "arctic", name: "Arctic", swatches: ["#0ea5e9", "#67e8f9", "#a5b4fc"] },
  { id: "midnight", name: "Midnight", swatches: ["#4f46e5", "#2563eb", "#a855f7"] },
  { id: "cyberpunk", name: "Cyberpunk", swatches: ["#d946ef", "#06b6d4", "#a3e635"] },
  { id: "monochrome", name: "Monochrome", swatches: ["#0f172a", "#64748b", "#cbd5e1"] },
];

const STORAGE_KEY = "aura_theme_v1";

function loadSavedTheme(): ThemeConfig {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_THEME;
    const parsed = JSON.parse(raw) as Partial<ThemeConfig>;
    return { ...DEFAULT_THEME, ...parsed };
  } catch {
    return DEFAULT_THEME;
  }
}

function getSystemAppearance(): ResolvedAppearance {
  if (typeof window === "undefined") return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

interface ThemeContextValue {
  theme: ThemeConfig;
  resolvedAppearance: ResolvedAppearance;
  updateTheme: (patch: Partial<ThemeConfig>) => void;
  resetTheme: () => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<ThemeConfig>(loadSavedTheme);
  const [sysAppearance, setSysAppearance] = useState<ResolvedAppearance>(getSystemAppearance);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => setSysAppearance(mq.matches ? "dark" : "light");
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const resolvedAppearance: ResolvedAppearance =
    theme.appearance === "system" ? sysAppearance : theme.appearance;

  useEffect(() => {
    const root = document.documentElement;
    root.dataset.appearance = resolvedAppearance;
    root.dataset.style = theme.style;
    root.dataset.palette = theme.palette;
    root.dataset.motion = theme.motion;
    root.dataset.density = theme.density;
    root.dataset.bgFx = theme.bgEffects ? "true" : "false";
    root.classList.toggle("dark", resolvedAppearance === "dark");

    if (theme.customAccent && /^#[0-9a-fA-F]{6}$/.test(theme.customAccent)) {
      root.style.setProperty("--p-1", theme.customAccent);
      root.style.setProperty("--p-orb-a", theme.customAccent);
    } else {
      root.style.removeProperty("--p-1");
      root.style.removeProperty("--p-orb-a");
    }

    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(theme));
    } catch {
      // ignore storage quota errors
    }
  }, [theme, resolvedAppearance]);

  const value = useMemo<ThemeContextValue>(
    () => ({
      theme,
      resolvedAppearance,
      updateTheme: (patch) => setTheme((prev) => ({ ...prev, ...patch })),
      resetTheme: () => setTheme(DEFAULT_THEME),
    }),
    [theme, resolvedAppearance],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme must be used inside ThemeProvider");
  return ctx;
}
