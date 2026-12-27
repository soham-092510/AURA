import { Check, Monitor, Moon, RotateCcw, Sparkles, Sun } from "lucide-react";
import {
  COLOR_PALETTES,
  DESIGN_STYLES,
  useTheme,
  type AppearanceMode,
  type ColorPalette,
  type DensityMode,
  type DesignStyle,
  type MotionIntensity,
} from "../theme/ThemeProvider";
import { AuraOrb } from "./AuraOrb";

function StyleMiniPreview({ styleId, isDark }: { styleId: DesignStyle; isDark: boolean }) {
  const baseBg = isDark ? "#0f1426" : "#edf3fb";
  const presets: Record<DesignStyle, { bg: string; card: string; border: string; shadow: string; radius: string }> = {
    glassmorphism: {
      bg: isDark ? "linear-gradient(135deg,#121636,#1e2958)" : "linear-gradient(135deg,#cfeaff,#e8dcff)",
      card: isDark ? "rgba(255,255,255,0.14)" : "rgba(255,255,255,0.68)",
      border: isDark ? "1px solid rgba(255,255,255,0.28)" : "1px solid rgba(255,255,255,0.9)",
      shadow: "0 8px 18px rgba(0,0,0,0.12)",
      radius: "10px",
    },
    "liquid-glass": {
      bg: isDark ? "linear-gradient(135deg,#190a3b,#0a2a4a)" : "linear-gradient(135deg,#f3d9ff,#d0efff,#ffe4ec)",
      card: isDark ? "rgba(255,255,255,0.18)" : "rgba(255,255,255,0.64)",
      border: "1px solid rgba(255,255,255,0.75)",
      shadow: "inset 0 1px 0 rgba(255,255,255,0.9), 0 8px 16px rgba(124,58,237,0.22)",
      radius: "14px",
    },
    claymorphism: {
      bg: isDark ? "#1e1938" : "#efeafd",
      card: isDark ? "#2d2552" : "#ffffff",
      border: "none",
      shadow: isDark
        ? "6px 6px 12px rgba(0,0,0,0.5), inset 0 2px 4px rgba(255,255,255,0.14)"
        : "6px 6px 12px rgba(124,58,237,0.18), -3px -3px 8px #ffffff, inset 0 -3px 6px rgba(124,58,237,0.08)",
      radius: "14px",
    },
    neumorphism: {
      bg: isDark ? "#1d2430" : "#e6edf5",
      card: isDark ? "#1d2430" : "#e6edf5",
      border: "none",
      shadow: isDark
        ? "5px 5px 10px #10151d, -5px -5px 10px #2a3344"
        : "5px 5px 10px #c5d0df, -5px -5px 10px #ffffff",
      radius: "12px",
    },
    brutalism: {
      bg: isDark ? "#141414" : "#f6f3eb",
      card: isDark ? "#1f1f1f" : "#ffffff",
      border: isDark ? "2px solid #f5f0e6" : "2px solid #111111",
      shadow: isDark ? "3px 3px 0px #f97316" : "3px 3px 0px #111111",
      radius: "2px",
    },
    bento: {
      bg: baseBg,
      card: isDark ? "#161d2e" : "#ffffff",
      border: isDark ? "1px solid rgba(255,255,255,0.1)" : "1px solid rgba(15,23,42,0.08)",
      shadow: "0 4px 10px rgba(0,0,0,0.08)",
      radius: "12px",
    },
    skeuomorphism: {
      bg: isDark ? "#171b22" : "#d8dee7",
      card: isDark
        ? "linear-gradient(180deg,#303744,#1d222b)"
        : "linear-gradient(180deg,#fdfdfe,#dfe5ee)",
      border: isDark ? "1px solid #485264" : "1px solid #aab4c4",
      shadow: "inset 0 1px 0 rgba(255,255,255,0.55), 0 4px 10px rgba(0,0,0,0.18)",
      radius: "8px",
    },
    spatial: {
      bg: isDark ? "linear-gradient(135deg,#070518,#1d1042)" : "linear-gradient(135deg,#e9e5ff,#d8ecff)",
      card: isDark ? "rgba(42,26,90,0.68)" : "rgba(255,255,255,0.72)",
      border: "1px solid rgba(168,85,247,0.5)",
      shadow: "0 12px 20px -6px rgba(124,58,237,0.45)",
      radius: "12px",
    },
  };
  const p = presets[styleId];
  return (
    <div
      className="relative flex h-20 w-full items-center gap-2 overflow-hidden p-2.5"
      style={{ background: p.bg, borderRadius: "12px" }}
    >
      <div
        className="h-full w-6 shrink-0"
        style={{ background: p.card, border: p.border, boxShadow: p.shadow, borderRadius: p.radius }}
      />
      <div className="grid h-full flex-1 grid-cols-2 gap-1.5">
        <div
          className="col-span-2 flex items-center gap-1.5 px-2"
          style={{ background: p.card, border: p.border, boxShadow: p.shadow, borderRadius: p.radius }}
        >
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: "var(--p-1)" }} />
          <span className="h-1.5 flex-1 rounded-full opacity-50" style={{ background: "var(--p-2)" }} />
        </div>
        <div
          style={{
            background: styleId === "bento" ? "var(--p-1)" : p.card,
            border: p.border,
            boxShadow: p.shadow,
            borderRadius: p.radius,
            opacity: styleId === "bento" ? 0.85 : 1,
          }}
        />
        <div
          style={{
            background: styleId === "brutalism" ? "var(--p-1)" : p.card,
            border: p.border,
            boxShadow: p.shadow,
            borderRadius: p.radius,
          }}
        />
      </div>
    </div>
  );
}

export function ThemeStudioView() {
  const { theme, resolvedAppearance, updateTheme, resetTheme } = useTheme();
  const isDark = resolvedAppearance === "dark";

  const appearances: { id: AppearanceMode; label: string; icon: typeof Sun }[] = [
    { id: "light", label: "Light", icon: Sun },
    { id: "dark", label: "Dark", icon: Moon },
    { id: "system", label: "System", icon: Monitor },
  ];

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-8">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="aura-heading text-2xl">
            <span className="aura-gradient-text">Theme Studio</span>
          </h1>
          <p className="mt-1 text-sm text-[var(--aura-muted)]">
            Combine any Appearance, Design Style, and Colour Collection with instant live preview.
            Preferences persist locally.
          </p>
        </div>
        <button
          type="button"
          onClick={resetTheme}
          className="aura-btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset defaults
        </button>
      </header>

      {/* Live preview hero */}
      <section className="aura-panel flex flex-col items-center justify-between gap-6 p-6 md:flex-row">
        <div className="flex items-center gap-5">
          <AuraOrb state="thinking" size="md" />
          <div>
            <p className="font-mono text-[11px] uppercase tracking-wider text-[var(--aura-subtle)]">
              Live Preview · {resolvedAppearance} · {theme.style} · {theme.palette}
            </p>
            <h2 className="aura-heading mt-1 text-xl text-[var(--aura-text)]">
              AURA Intelligence Surface
            </h2>
            <div className="mt-2.5 flex flex-wrap items-center gap-2">
              <span className="aura-badge aura-badge-ok px-2.5 py-0.5 text-xs font-medium">Supported</span>
              <span className="aura-badge aura-badge-err px-2.5 py-0.5 text-xs font-medium">Contradicted</span>
              <span className="aura-badge aura-badge-warn px-2.5 py-0.5 text-xs font-medium">Context conflict</span>
              <span className="aura-badge aura-badge-info px-2.5 py-0.5 text-xs font-medium">Analysing</span>
            </div>
          </div>
        </div>
        <div className="flex w-full flex-col gap-2 sm:w-auto sm:min-w-[230px]">
          <input
            type="text"
            readOnly
            value="Ask or verify anything…"
            aria-label="Theme input preview"
            className="aura-input px-3 py-2 text-xs"
          />
          <button type="button" className="aura-btn-primary inline-flex items-center justify-center gap-1.5 px-4 py-2 text-xs">
            <Sparkles className="h-3.5 w-3.5" />
            Primary Action Button
          </button>
        </div>
      </section>

      {/* Appearance & Controls */}
      <section className="grid gap-4 lg:grid-cols-3">
        <div className="aura-panel p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--aura-muted)]">
            Appearance
          </h2>
          <div className="mt-3 grid grid-cols-3 gap-2">
            {appearances.map((a) => {
              const Icon = a.icon;
              const active = theme.appearance === a.id;
              return (
                <button
                  key={a.id}
                  type="button"
                  onClick={() => updateTheme({ appearance: a.id })}
                  className={`flex flex-col items-center gap-1.5 rounded-xl border p-3 text-xs font-medium transition-all ${
                    active
                      ? "border-transparent text-[var(--p-fg)] shadow-md"
                      : "border-[var(--aura-border)] bg-[var(--aura-well)] text-[var(--aura-muted)] hover:text-[var(--aura-text)]"
                  }`}
                  style={
                    active
                      ? { background: "linear-gradient(135deg, var(--p-1), var(--p-2))" }
                      : undefined
                  }
                >
                  <Icon className="h-4 w-4" />
                  <span>{a.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        <div className="aura-panel p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--aura-muted)]">
            Motion &amp; Density
          </h2>
          <div className="mt-3 space-y-2.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[var(--aura-muted)]">Animation</span>
              <div className="flex gap-1">
                {(["calm", "balanced", "expressive"] as MotionIntensity[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => updateTheme({ motion: m })}
                    className={`rounded-md px-2 py-1 capitalize ${
                      theme.motion === m
                        ? "bg-[var(--p-1)] text-[var(--p-fg)]"
                        : "bg-[var(--aura-well)] text-[var(--aura-muted)]"
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-[var(--aura-muted)]">Density</span>
              <div className="flex gap-1">
                {(["comfortable", "compact"] as DensityMode[]).map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => updateTheme({ density: d })}
                    className={`rounded-md px-2 py-1 capitalize ${
                      theme.density === d
                        ? "bg-[var(--p-1)] text-[var(--p-fg)]"
                        : "bg-[var(--aura-well)] text-[var(--aura-muted)]"
                    }`}
                  >
                    {d}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div className="aura-panel p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--aura-muted)]">
            Custom Accent &amp; Effects
          </h2>
          <div className="mt-3 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-[var(--aura-muted)]">Accent override</span>
              <div className="flex items-center gap-2">
                <input
                  type="color"
                  aria-label="Custom accent color"
                  value={theme.customAccent || "#7c3aed"}
                  onChange={(e) => updateTheme({ customAccent: e.target.value })}
                  className="h-7 w-9 cursor-pointer rounded border border-[var(--aura-border)] bg-transparent"
                />
                {theme.customAccent && (
                  <button
                    type="button"
                    onClick={() => updateTheme({ customAccent: "" })}
                    className="text-[11px] underline text-[var(--aura-muted)]"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>
            <label className="flex cursor-pointer items-center justify-between">
              <span className="text-[var(--aura-muted)]">Ambient mesh &amp; grid</span>
              <input
                type="checkbox"
                checked={theme.bgEffects}
                onChange={(e) => updateTheme({ bgEffects: e.target.checked })}
                className="h-4 w-4 accent-[var(--p-1)]"
              />
            </label>
          </div>
        </div>
      </section>

      {/* Eight Design Languages */}
      <section className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--aura-muted)]">
          Design Languages (8 Styles)
        </h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {DESIGN_STYLES.map((st) => {
            const active = theme.style === st.id;
            return (
              <button
                key={st.id}
                type="button"
                onClick={() => updateTheme({ style: st.id })}
                className={`aura-panel aura-panel-interactive flex flex-col gap-2.5 p-3 text-left ${
                  active ? "ring-2 ring-[var(--p-1)]" : ""
                }`}
              >
                <StyleMiniPreview styleId={st.id} isDark={isDark} />
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-[var(--aura-text)]">{st.name}</p>
                    <p className="mt-0.5 text-[11px] leading-snug text-[var(--aura-muted)]">
                      {st.tagline}
                    </p>
                  </div>
                  {active && (
                    <span
                      className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-white"
                      style={{ background: "var(--p-1)" }}
                    >
                      <Check className="h-3 w-3" />
                    </span>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Ten Colour Collections */}
      <section className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--aura-muted)]">
          Colour Collections (10 Palettes)
        </h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {COLOR_PALETTES.map((pal) => {
            const active = theme.palette === pal.id && !theme.customAccent;
            return (
              <button
                key={pal.id}
                type="button"
                onClick={() => updateTheme({ palette: pal.id as ColorPalette, customAccent: "" })}
                className={`aura-panel aura-panel-interactive flex flex-col gap-2 p-3 text-left ${
                  active ? "ring-2 ring-[var(--p-1)]" : ""
                }`}
              >
                <div className="flex h-8 w-full overflow-hidden rounded-lg">
                  {pal.swatches.map((hex) => (
                    <span key={hex} className="h-full flex-1" style={{ background: hex }} />
                  ))}
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[var(--aura-text)]">{pal.name}</span>
                  {active && <Check className="h-3.5 w-3.5" style={{ color: "var(--p-1)" }} />}
                </div>
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
}
