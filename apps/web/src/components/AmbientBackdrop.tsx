import { useTheme } from "../theme/ThemeProvider";

export function AmbientBackdrop() {
  const { theme } = useTheme();
  if (!theme.bgEffects) return null;

  return (
    <div
      className="aura-grid-backdrop pointer-events-none fixed inset-0 z-0 overflow-hidden"
      aria-hidden="true"
    >
      {/* Mesh gradient orbs (GPU-composited transform only) */}
      <div
        className="aura-ambient-blob absolute -left-[12%] -top-[18%] h-[58vw] w-[58vw] max-h-[760px] max-w-[760px] rounded-full blur-3xl"
        style={{
          background: "var(--p-orb-a)",
          opacity: "var(--aura-mesh-alpha)",
          animation: "aura-drift-a 20s ease-in-out infinite",
        }}
      />
      <div
        className="aura-ambient-blob absolute -bottom-[20%] -right-[10%] h-[52vw] w-[52vw] max-h-[680px] max-w-[680px] rounded-full blur-3xl"
        style={{
          background: "var(--p-orb-b)",
          opacity: "var(--aura-mesh-alpha)",
          animation: "aura-drift-b 24s ease-in-out infinite",
        }}
      />
      <div
        className="aura-ambient-blob absolute left-[36%] top-[42%] h-[36vw] w-[36vw] max-h-[460px] max-w-[460px] rounded-full blur-3xl"
        style={{
          background: "var(--p-orb-c)",
          opacity: "calc(var(--aura-mesh-alpha) * 0.65)",
          animation: "aura-drift-a 28s ease-in-out infinite reverse",
        }}
      />
    </div>
  );
}
