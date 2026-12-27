"""API request, response, model, health, and verification report schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from aura_core.schemas.claims import AtomicClaim, ClaimVerification, VerificationStatus
from aura_core.schemas.permissions import PrivacyClassification


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ErrorResponse(BaseModel):
    error: str
    detail: str
    code: str
    request_id: str | None = None


class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str = Field(..., min_length=1, max_length=20000)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=20000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=50)
    model: str | None = None
    use_cloud: bool = False
    cloud_consent: bool = False
    privacy: PrivacyClassification = PrivacyClassification.PRIVATE
    system_prompt: str | None = Field(default=None, max_length=4000)


class ChatResponse(BaseModel):
    reply: str
    model_used: str
    provider: str
    is_local: bool
    latency_ms: float
    routing_reason: str
    warning: str | None = None


class ClaimExtractRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=30000)
    use_llm: bool = True
    model: str | None = None
    use_cloud: bool = False
    cloud_consent: bool = False


class ClaimExtractResponse(BaseModel):
    claims: list[AtomicClaim]
    extraction_method: str
    model_used: str | None = None
    latency_ms: float
    warnings: list[str] = Field(default_factory=list)


class ClaimCheckRequest(BaseModel):
    claim_text: str = Field(..., min_length=1, max_length=4000)
    context_text: str | None = Field(default=None, max_length=30000)
    conversation_history: list[ChatMessage] = Field(default_factory=list, max_length=50)
    doc_ids: list[str] | None = None


class VerifyRequest(BaseModel):
    answer_text: str = Field(..., min_length=1, max_length=30000)
    question: str | None = Field(default=None, max_length=4000)
    context_text: str | None = Field(default=None, max_length=50000)
    conversation_history: list[ChatMessage] = Field(default_factory=list, max_length=50)
    doc_ids: list[str] | None = None
    use_llm: bool = True
    model: str | None = None
    use_cloud: bool = False
    cloud_consent: bool = False
    privacy: PrivacyClassification = PrivacyClassification.PRIVATE


class ReportSummary(BaseModel):
    report_id: str
    created_at: datetime
    question: str | None = None
    answer_preview: str
    total_claims: int
    supported_count: int
    contradicted_count: int
    context_conflict_count: int
    insufficient_evidence_count: int
    unverifiable_count: int
    not_applicable_count: int
    overall_status: str
    model_used: str | None = None
    latency_ms: float


class VerificationReport(BaseModel):
    report_id: str
    created_at: datetime = Field(default_factory=utc_now)
    question: str | None = None
    original_answer: str
    revised_answer: str
    revision_notes: list[str] = Field(default_factory=list)
    claims: list[ClaimVerification]
    counts: dict[VerificationStatus, int]
    overall_status: str
    extraction_method: str
    model_used: str | None = None
    provider: str | None = None
    is_local: bool = True
    sources_consulted: list[str] = Field(default_factory=list)
    latency_ms: float
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(
        default_factory=lambda: [
            "Absence of contradicting evidence is NEVER treated as proof that a claim is true.",
            "External live web search is not enabled in AURA v0.1; factual claims without uploaded documents, supplied context, or deterministic checks are marked INSUFFICIENT_EVIDENCE.",
            "Verdicts use deterministic checks (math AST, Python syntax) and local lexical/context evidence comparison; subtle semantic paraphrases may require human review.",
        ]
    )

    def to_summary(self) -> ReportSummary:
        preview = self.original_answer.strip().replace("\n", " ")
        if len(preview) > 140:
            preview = preview[:137] + "..."
        return ReportSummary(
            report_id=self.report_id,
            created_at=self.created_at,
            question=self.question,
            answer_preview=preview,
            total_claims=len(self.claims),
            supported_count=self.counts.get(VerificationStatus.SUPPORTED, 0),
            contradicted_count=self.counts.get(VerificationStatus.CONTRADICTED, 0),
            context_conflict_count=self.counts.get(VerificationStatus.CONTEXT_CONFLICT, 0),
            insufficient_evidence_count=self.counts.get(
                VerificationStatus.INSUFFICIENT_EVIDENCE, 0
            ),
            unverifiable_count=self.counts.get(VerificationStatus.UNVERIFIABLE, 0),
            not_applicable_count=self.counts.get(VerificationStatus.NOT_APPLICABLE, 0),
            overall_status=self.overall_status,
            model_used=self.model_used,
            latency_ms=self.latency_ms,
        )


class ModelInfo(BaseModel):
    name: str
    provider: str
    is_local: bool
    available: bool
    size_bytes: int | None = None
    modified_at: str | None = None
    notes: str | None = None


class ModelsResponse(BaseModel):
    default_local_model: str
    ollama_reachable: bool
    cloud_configured: bool
    cloud_allowed: bool
    models: list[ModelInfo]


class HealthResponse(BaseModel):
    status: str  # ok | degraded
    version: str
    environment: str
    ollama_reachable: bool
    ollama_models_count: int
    default_local_model: str
    cloud_configured: bool
    cloud_allowed: bool
    database_ok: bool
    documents_count: int
    reports_count: int
    capabilities: dict[str, Any]
