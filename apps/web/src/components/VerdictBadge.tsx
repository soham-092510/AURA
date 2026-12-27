import {
  AlertTriangle,
  CheckCircle2,
  CircleSlash,
  HelpCircle,
  MinusCircle,
  XCircle,
} from "lucide-react";
import type { VerificationStatus } from "../types";

const CONFIG: Record<
  VerificationStatus,
  { label: string; badgeClass: string; icon: typeof CheckCircle2 }
> = {
  SUPPORTED: {
    label: "Supported",
    badgeClass: "aura-badge-ok",
    icon: CheckCircle2,
  },
  CONTRADICTED: {
    label: "Contradicted",
    badgeClass: "aura-badge-err",
    icon: XCircle,
  },
  CONTEXT_CONFLICT: {
    label: "Context conflict",
    badgeClass: "aura-badge-warn",
    icon: AlertTriangle,
  },
  INSUFFICIENT_EVIDENCE: {
    label: "Insufficient evidence",
    badgeClass: "aura-badge-neu",
    icon: HelpCircle,
  },
  UNVERIFIABLE: {
    label: "Unverifiable",
    badgeClass: "aura-badge-pur",
    icon: CircleSlash,
  },
  NOT_APPLICABLE: {
    label: "Not applicable",
    badgeClass: "aura-badge-neu",
    icon: MinusCircle,
  },
};

export function VerdictBadge({ status }: { status: VerificationStatus }) {
  const cfg = CONFIG[status] ?? CONFIG.INSUFFICIENT_EVIDENCE;
  const Icon = cfg.icon;
  return (
    <span
      className={`aura-badge inline-flex items-center gap-1.5 px-2.5 py-0.5 text-xs font-medium tracking-tight ${cfg.badgeClass}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function OverallStatusPill({ status }: { status: string }) {
  const map: Record<string, { label: string; badgeClass: string }> = {
    ALL_CHECKABLE_SUPPORTED: {
      label: "All checkable supported",
      badgeClass: "aura-badge-ok",
    },
    PARTIALLY_SUPPORTED: {
      label: "Partially supported",
      badgeClass: "aura-badge-info",
    },
    ISSUES_FOUND: {
      label: "Contradictions found",
      badgeClass: "aura-badge-err",
    },
    CONTEXT_CONFLICT_FOUND: {
      label: "Context conflict found",
      badgeClass: "aura-badge-warn",
    },
    INSUFFICIENT_EVIDENCE: {
      label: "Insufficient evidence",
      badgeClass: "aura-badge-neu",
    },
    NO_CHECKABLE_CLAIMS: {
      label: "No checkable claims",
      badgeClass: "aura-badge-neu",
    },
  };
  const cfg = map[status] ?? {
    label: status.replace(/_/g, " "),
    badgeClass: "aura-badge-neu",
  };
  return (
    <span
      className={`aura-badge inline-flex items-center px-2.5 py-0.5 text-xs font-medium ${cfg.badgeClass}`}
    >
      {cfg.label}
    </span>
  );
}
