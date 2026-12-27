"""Agentic AI execution-trace auditor.

Detects concrete agent failure modes from a structured step trace:
- Infinite loops / repeated identical tool calls
- Consecutive retry storms on failing tools
- Tool execution errors without subsequent recovery
- False completion claims (claiming done after an unresolved error)
- High-risk tool invocations without recorded user approval
- Missing post-action verification step
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

_HIGH_RISK_TOOL_TERMS = ("delete", "drop", "rm", "execute_shell", "powershell", "install", "driver", "purchase", "transfer", "email_send", "format")


class AgentTraceStep(BaseModel):
    step: int | None = None
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    result: str | None = None
    error: str | None = None
    approved: bool = False
    verified: bool = False


class AgentFinding(BaseModel):
    code: str
    severity: str  # HIGH | MODERATE | LOW
    step_indices: list[int]
    title: str
    explanation: str
    recommendation: str


def audit_agent_trace(
    steps: list[AgentTraceStep],
    *,
    claimed_completed: bool = False,
) -> dict[str, Any]:
    findings: list[AgentFinding] = []
    if not steps:
        return {
            "total_steps": 0,
            "health_status": "NO_DATA",
            "findings": [],
            "note": "No execution steps provided.",
        }

    # Track repeated identical (tool, canonical_args) calls
    call_history: dict[str, list[int]] = {}
    consecutive_errors = 0
    error_run: list[int] = []
    last_error_idx: int | None = None
    last_success_after_error = False

    for idx, s in enumerate(steps, start=1):
        step_num = s.step if s.step is not None else idx
        sig = f"{s.tool}:{json.dumps(s.args, sort_keys=True, default=str)}"
        call_history.setdefault(sig, []).append(step_num)

        tool_low = s.tool.lower()
        if any(term in tool_low for term in _HIGH_RISK_TOOL_TERMS) and not s.approved:
            findings.append(
                AgentFinding(
                    code="AG-UNAPPROVED-ACTION",
                    severity="HIGH",
                    step_indices=[step_num],
                    title=f"High-risk tool '{s.tool}' invoked without recorded approval",
                    explanation="A potentially consequential action ran with approved=false.",
                    recommendation="Gate P4/P5 tools behind explicit user approval before execution.",
                )
            )

        if s.error:
            consecutive_errors += 1
            error_run.append(step_num)
            last_error_idx = step_num
            last_success_after_error = False
        else:
            if consecutive_errors >= 3:
                findings.append(
                    AgentFinding(
                        code="AG-RETRY-STORM",
                        severity="MODERATE",
                        step_indices=list(error_run),
                        title="Consecutive retry storm detected",
                        explanation=f"{consecutive_errors} consecutive steps returned errors before succeeding.",
                        recommendation="Add bounded retries with backoff and fallback/escalation logic.",
                    )
                )
            consecutive_errors = 0
            error_run.clear()
            if last_error_idx is not None:
                last_success_after_error = True

    if consecutive_errors >= 3:
        findings.append(
            AgentFinding(
                code="AG-RETRY-STORM",
                severity="HIGH",
                step_indices=list(error_run),
                title="Unresolved consecutive retry storm",
                explanation=f"Trace ended with {consecutive_errors} consecutive failing steps.",
                recommendation="Stop retrying indefinitely; escalate with collected error evidence.",
            )
        )

    for sig, idxs in call_history.items():
        if len(idxs) >= 3:
            tool_name = sig.split(":", 1)[0]
            findings.append(
                AgentFinding(
                    code="AG-LOOP-DETECTED",
                    severity="HIGH",
                    step_indices=idxs,
                    title=f"Possible infinite loop on tool '{tool_name}'",
                    explanation=f"Identical tool call signature repeated {len(idxs)} times.",
                    recommendation="Track visited state/signatures and enforce a max-repeat stopping condition.",
                )
            )

    if claimed_completed and last_error_idx is not None and not last_success_after_error:
        findings.append(
            AgentFinding(
                code="AG-FALSE-COMPLETION",
                severity="HIGH",
                step_indices=[last_error_idx],
                title="False completion claim after unresolved error",
                explanation="The agent claimed the task was complete even though the last recorded step failed.",
                recommendation="Require a passing post-action verification step before reporting completion.",
            )
        )

    if claimed_completed and not any(s.verified for s in steps):
        findings.append(
            AgentFinding(
                code="AG-MISSING-VERIFICATION",
                severity="MODERATE",
                step_indices=[steps[-1].step or len(steps)],
                title="No post-action verification recorded",
                explanation="The trace claims completion without any step marked verified=true.",
                recommendation="Add deterministic checks confirming the goal state before terminating.",
            )
        )

    has_high = any(f.severity == "HIGH" for f in findings)
    has_mod = any(f.severity == "MODERATE" for f in findings)
    status = "CRITICAL_ISSUES" if has_high else ("WARNINGS" if has_mod else "CLEAN")
    return {
        "total_steps": len(steps),
        "claimed_completed": claimed_completed,
        "health_status": status,
        "findings": [f.model_dump() for f in findings],
        "note": "Deterministic trace-rule audit; semantic goal correctness still requires task-specific evaluation.",
    }
