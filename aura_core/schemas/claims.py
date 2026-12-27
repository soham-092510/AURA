"""Claim extraction, classification, and verification status schemas."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from aura_core.schemas.evidence import EvidenceItem


class ClaimType(str, Enum):
    FACTUAL = "FACTUAL"
    NUMERICAL = "NUMERICAL"
    HISTORICAL = "HISTORICAL"
    TEMPORAL = "TEMPORAL"
    MATHEMATICAL = "MATHEMATICAL"
    LOGICAL = "LOGICAL"
    CAUSAL = "CAUSAL"
    CONTEXT_DEPENDENT = "CONTEXT_DEPENDENT"
    DOCUMENT_DERIVED = "DOCUMENT_DERIVED"
    PROGRAMMING = "PROGRAMMING"
    API_RELATED = "API_RELATED"
    OPINION = "OPINION"
    PREDICTION = "PREDICTION"
    UNVERIFIABLE = "UNVERIFIABLE"


class VerificationStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    CONTEXT_CONFLICT = "CONTEXT_CONFLICT"
    UNVERIFIABLE = "UNVERIFIABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class AtomicClaim(BaseModel):
    claim_id: str = Field(..., description="Stable ID within a verification report, e.g. C1")
    text: str = Field(..., min_length=1, description="Atomic, self-contained statement")
    claim_type: ClaimType = ClaimType.FACTUAL
    source_span: str | None = Field(
        default=None, description="Original sentence/fragment this claim came from"
    )
    extraction_method: str = Field(
        default="deterministic", description="Either 'llm', 'deterministic', or 'llm+fallback'"
    )


class ClaimVerification(BaseModel):
    claim: AtomicClaim
    status: VerificationStatus
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Heuristic/calibrated confidence in the verdict (0.0 to 1.0). Never a guarantee.",
    )
    method: str = Field(
        ...,
        description="Verification method used, e.g. 'deterministic_math', 'document_retrieval', 'context_comparison', 'abstained'",
    )
    rationale: str = Field(..., description="Plain-language explanation grounded in evidence")
    evidence: list[EvidenceItem] = Field(default_factory=list)
    suggested_correction: str | None = None
