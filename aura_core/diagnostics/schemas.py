"""Schemas for Universal Diagnostic sessions, hypotheses, action plans, and timeline."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from aura_core.safety.consequence_engine import ConsequenceAssessment
from aura_core.taxonomy.ontology import RootCauseCategory


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RootCauseHypothesis(BaseModel):
    hypothesis_id: str
    title: str
    category: RootCauseCategory
    confidence: float = Field(..., ge=0.0, le=1.0)
    status: str  # HYPOTHESIS | SUPPORTED_INDICATOR | RULED_OUT_INDICATOR | UNCONFIRMED
    supporting_evidence: list[str]
    next_check: str


class ActionPlanItem(BaseModel):
    action_id: str
    action_type: str
    title: str
    description: str
    approval_status: str = "PENDING_APPROVAL"  # PENDING_APPROVAL | APPROVED | REJECTED | EXECUTED | ROLLED_BACK
    approved_at: datetime | None = None
    executed_at: datetime | None = None
    execution_result: dict[str, Any] | None = None
    consequence: ConsequenceAssessment


class TimelineEvent(BaseModel):
    timestamp: datetime = Field(default_factory=utc_now)
    stage: str
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)


class DiagnosticSession(BaseModel):
    session_id: str
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    domain: str
    workflow_type: str  # camera | performance | network | system | software | agent_trace | machina_telemetry
    complaint: str
    status: str  # DIAGNOSED | AWAITING_APPROVAL | EXECUTED | CANCELLED | ROLLED_BACK
    evidence: dict[str, Any]
    hypotheses: list[RootCauseHypothesis]
    action_plans: list[ActionPlanItem]
    timeline: list[TimelineEvent]
    verification_notes: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    honesty_note: str = (
        "Hypotheses are ranked from observed read-only evidence and are NOT confirmed root causes "
        "until verified by targeted tests."
    )
