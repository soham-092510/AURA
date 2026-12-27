import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Pause, Play, X } from "lucide-react";

interface FreezeOverlayProps {
  commandLabel?: string;
  onResume: () => void;
  onDismiss: () => void;
}

/**
 * Interactive 1.0s -> 0.0s FREEZE confirmation overlay.
 *
 * IMPORTANT: The actual STOP signal has ALREADY executed before this component mounts.
 * The 1.0s countdown uses real elapsed time (performance.now()) strictly as visual
 * confirmation of the frozen state — and stays frozen until the user clicks Resume.
 */
export function FreezeOverlay({
  commandLabel = "STOP",
  onResume,
  onDismiss,
}: FreezeOverlayProps) {
  const [remainingMs, setRemainingMs] = useState(1000);
  const doneCounting = remainingMs <= 0;

  useEffect(() => {
    const start = performance.now();
    let raf = 0;
    const tick = (now: number) => {
      const elapsed = now - start;
      const next = Math.max(0, 1000 - elapsed);
      setRemainingMs(next);
      if (next > 0) {
        raf = requestAnimationFrame(tick);
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  const progress = remainingMs / 1000; // 1.0 -> 0.0
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - progress);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.14 }}
      role="alertdialog"
      aria-modal="true"
      aria-label="AURA frozen state"
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/55 p-4 backdrop-blur-md"
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.94, opacity: 0 }}
        transition={{ type: "spring", stiffness: 420, damping: 28 }}
        className="aura-panel relative flex w-full max-w-sm flex-col items-center gap-4 p-7 text-center"
      >
        <div className="relative flex h-36 w-36 items-center justify-center">
          <svg viewBox="0 0 132 132" className="h-full w-full -rotate-90">
            <circle
              cx="66"
              cy="66"
              r={radius}
              fill="none"
              stroke="var(--aura-border-strong)"
              strokeWidth="8"
              opacity="0.45"
            />
            <circle
              cx="66"
              cy="66"
              r={radius}
              fill="none"
              stroke={doneCounting ? "#fb7185" : "var(--p-2)"}
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <Pause className="mb-1 h-5 w-5 text-rose-500" />
            <span className="font-mono text-2xl font-bold tabular-nums text-[var(--aura-text)]">
              {(remainingMs / 1000).toFixed(1)}s
            </span>
          </div>
        </div>

        <div>
          <p className="font-mono text-xs font-bold uppercase tracking-[0.22em] text-rose-500">
            {doneCounting ? "Paused · Frozen" : "Freezing Now"}
          </p>
          <h2 className="aura-heading mt-1 text-xl text-[var(--aura-text)]">
            Stopped on “{commandLabel}”
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-[var(--aura-muted)]">
            Speech halted, queued actions cancelled, and nothing will resume automatically until you
            choose.
          </p>
        </div>

        <div className="flex w-full gap-2 pt-1">
          <button
            type="button"
            onClick={onResume}
            className="aura-btn-primary flex flex-1 items-center justify-center gap-1.5 px-4 py-2.5 text-xs"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            Resume
          </button>
          <button
            type="button"
            onClick={onDismiss}
            className="aura-btn-secondary flex items-center justify-center gap-1.5 px-4 py-2.5 text-xs font-medium"
          >
            <X className="h-3.5 w-3.5" />
            Keep Paused
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
