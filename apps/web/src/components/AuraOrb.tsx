import { motion } from "framer-motion";
import { Check } from "lucide-react";

export type OrbState =
  | "idle"
  | "listening"
  | "thinking"
  | "responding"
  | "analysing"
  | "completed";

interface AuraOrbProps {
  state?: OrbState;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const SIZE_MAP = {
  sm: 56,
  md: 96,
  lg: 148,
};

const STATE_LABEL: Record<OrbState, string> = {
  idle: "Ready",
  listening: "Listening…",
  thinking: "Reasoning…",
  responding: "Responding…",
  analysing: "Verifying evidence…",
  completed: "Verified",
};

export function AuraOrb({ state = "idle", size = "lg", className = "" }: AuraOrbProps) {
  const px = SIZE_MAP[size];
  const isThinking = state === "thinking" || state === "analysing";
  const isListening = state === "listening";
  const isResponding = state === "responding";
  const isDone = state === "completed";

  return (
    <div
      className={`relative inline-flex select-none items-center justify-center ${className}`}
      style={{ width: px, height: px }}
      role="img"
      aria-label={`AURA intelligence status: ${STATE_LABEL[state]}`}
    >
      {/* Outer luminous aura halo */}
      <motion.div
        animate={{
          scale: isResponding ? [1, 1.24, 1.04] : isThinking ? [1, 1.16, 1] : [1, 1.08, 1],
          opacity: isResponding ? [0.55, 0.85, 0.55] : [0.38, 0.6, 0.38],
        }}
        transition={{
          duration: isResponding ? 1.4 : isThinking ? 2.0 : 4.2,
          repeat: Infinity,
          ease: "easeInOut",
        }}
        className="aura-orb-breathe absolute inset-[-14%] rounded-full blur-2xl"
        style={{
          background:
            "conic-gradient(from 0deg, var(--p-orb-a), var(--p-orb-b), var(--p-orb-c), var(--p-orb-a))",
        }}
      />

      {/* Orbital ring(s) for thinking / analysing / spatial depth */}
      <svg
        viewBox="0 0 120 120"
        className="aura-orb-spin pointer-events-none absolute inset-[-12%] h-[124%] w-[124%]"
        style={{
          animation: isThinking
            ? "aura-spin-slow 5s linear infinite"
            : isResponding
              ? "aura-spin-slow 8s linear infinite"
              : "aura-spin-slow 18s linear infinite",
        }}
      >
        <defs>
          <linearGradient id="aura-ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="var(--p-orb-a)" stopOpacity="0.85" />
            <stop offset="50%" stopColor="var(--p-orb-b)" stopOpacity="0.65" />
            <stop offset="100%" stopColor="var(--p-orb-c)" stopOpacity="0.1" />
          </linearGradient>
        </defs>
        <circle
          cx="60"
          cy="60"
          r="54"
          fill="none"
          stroke="url(#aura-ring-grad)"
          strokeWidth={isThinking ? "2.4" : "1.4"}
          strokeDasharray={state === "analysing" ? "14 8 4 8" : "90 40"}
          strokeLinecap="round"
        />
        {isThinking && (
          <>
            <circle cx="60" cy="6" r="3.5" fill="var(--p-orb-b)" />
            <circle cx="114" cy="60" r="3" fill="var(--p-orb-c)" />
            <circle cx="6" cy="60" r="2.6" fill="var(--p-orb-a)" />
          </>
        )}
      </svg>

      {/* Main iridescent glass sphere */}
      <motion.div
        animate={{
          scale: isListening ? [1, 1.07, 0.98, 1.04, 1] : isDone ? [1, 1.08, 1] : [1, 1.03, 1],
        }}
        transition={{
          duration: isListening ? 1.2 : isDone ? 0.65 : 3.8,
          repeat: isDone ? 0 : Infinity,
          ease: "easeInOut",
        }}
        className="relative flex h-full w-full items-center justify-center overflow-hidden rounded-full"
        style={{
          background:
            "radial-gradient(circle at 28% 24%, rgba(255,255,255,0.92) 0%, rgba(255,255,255,0.22) 26%, var(--p-orb-a) 52%, var(--p-orb-b) 78%, var(--p-orb-c) 100%)",
          boxShadow:
            "inset -8px -12px 24px rgba(15, 23, 42, 0.25), inset 6px 8px 18px rgba(255, 255, 255, 0.72), 0 18px 36px -12px var(--p-1)",
        }}
      >
        {/* Specular liquid glass highlight */}
        <span
          className="pointer-events-none absolute left-[16%] top-[12%] h-[34%] w-[46%] rounded-full opacity-75 blur-[2px]"
          style={{
            background:
              "linear-gradient(180deg, rgba(255,255,255,0.95) 0%, rgba(255,255,255,0) 100%)",
            transform: "rotate(-22deg)",
          }}
        />

        {/* Secondary internal iridescent sheen */}
        <span
          className="pointer-events-none absolute bottom-[8%] right-[10%] h-[36%] w-[42%] rounded-full opacity-60 blur-md"
          style={{ background: "var(--p-orb-b)" }}
        />

        {/* Listening reactive waveform */}
        {isListening && (
          <div className="relative z-10 flex items-center gap-1" aria-hidden="true">
            {[0, 1, 2, 3, 4].map((i) => (
              <span
                key={i}
                className="aura-wave-bar w-1 rounded-full bg-white/95 shadow-sm"
                style={{
                  height: size === "sm" ? 18 : size === "md" ? 28 : 42,
                  animation: `aura-wave ${0.7 + (i % 3) * 0.18}s ease-in-out ${i * 0.1}s infinite`,
                }}
              />
            ))}
          </div>
        )}

        {/* Analysing scan bar */}
        {state === "analysing" && (
          <motion.span
            animate={{ y: ["-120%", "120%"] }}
            transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
            className="pointer-events-none absolute inset-x-0 h-[3px] bg-white/85 blur-[1px]"
          />
        )}

        {/* Completed check emblem */}
        {isDone && (
          <motion.span
            initial={{ scale: 0.4, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ type: "spring", stiffness: 420, damping: 22 }}
            className="relative z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/90 text-emerald-600 shadow-lg"
          >
            <Check className="h-5 w-5 stroke-[2.8]" />
          </motion.span>
        )}
      </motion.div>
    </div>
  );
}
