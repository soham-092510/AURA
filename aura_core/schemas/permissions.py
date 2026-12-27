"""Permission levels (P0–P5), privacy classification, and audit log schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PermissionLevel(str, Enum):
    P0_PUBLIC_CHAT = "P0"  # General conversation and public information
    P1_READ_SUPPLIED = "P1"  # Read supplied files and context
    P2_INSPECT_LOCAL = "P2"  # Inspect authorised local information
    P3_EXTERNAL_CLOUD = "P3"  # Communicate with external services or cloud models
    P4_MODIFY_FILES_SETTINGS = "P4"  # Modify user files and system settings
    P5_EXECUTE_SYSTEM = "P5"  # Execute system commands / consequential actions


class PrivacyClassification(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    PRIVATE = "PRIVATE"
    SENSITIVE = "SENSITIVE"


class PrivacySettings(BaseModel):
    local_only: bool = True
    allow_cloud_models: bool = False
    cloud_configured: bool = False
    require_cloud_consent: bool = True
    default_local_model: str
    cloud_model: str | None = None
    ollama_base_url: str
    note: str = (
        "Local-first policy active. Private documents and conversations stay on this machine "
        "unless cloud models are explicitly enabled AND consent is granted per request."
    )


class AuditEntry(BaseModel):
    audit_id: str
    timestamp: datetime = Field(default_factory=utc_now)
    permission_level: PermissionLevel
    action: str
    purpose: str
    affected_system: str = "aura_core"
    decision: str  # ALLOWED, DENIED, BLOCKED_POLICY
    outcome: str  # SUCCESS, ERROR, SKIPPED
    details: dict[str, Any] = Field(default_factory=dict)
