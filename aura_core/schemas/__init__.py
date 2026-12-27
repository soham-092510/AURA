"""Shared Pydantic schemas for AURA."""

from aura_core.schemas.claims import (
    AtomicClaim,
    ClaimType,
    ClaimVerification,
    VerificationStatus,
)
from aura_core.schemas.evidence import (
    DocumentChunk,
    DocumentRecord,
    EvidenceItem,
    SourceType,
)
from aura_core.schemas.permissions import (
    AuditEntry,
    PermissionLevel,
    PrivacyClassification,
    PrivacySettings,
)
from aura_core.schemas.reports import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    ClaimCheckRequest,
    ClaimExtractRequest,
    ClaimExtractResponse,
    ErrorResponse,
    HealthResponse,
    ModelInfo,
    ModelsResponse,
    ReportSummary,
    VerificationReport,
    VerifyRequest,
)

__all__ = [
    "AtomicClaim",
    "AuditEntry",
    "ChatMessage",
    "ChatRequest",
    "ChatResponse",
    "ClaimCheckRequest",
    "ClaimExtractRequest",
    "ClaimExtractResponse",
    "ClaimType",
    "ClaimVerification",
    "DocumentChunk",
    "DocumentRecord",
    "ErrorResponse",
    "EvidenceItem",
    "HealthResponse",
    "ModelInfo",
    "ModelsResponse",
    "PermissionLevel",
    "PrivacyClassification",
    "PrivacySettings",
    "ReportSummary",
    "SourceType",
    "VerificationReport",
    "VerificationStatus",
    "VerifyRequest",
]
