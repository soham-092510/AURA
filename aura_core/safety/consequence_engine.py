"""Pre-Repair Impact and Regression Prediction Engine.

Rule: NEVER claim an action is "100% safe". Risk assessment is evidence-based,
never a guarantee. Always disclose reversibility and affected components.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from aura_core.schemas.permissions import PermissionLevel


class RiskLevel(str, Enum):
    LOW = "LOW_RISK"
    MODERATE = "MODERATE_RISK"
    HIGH = "HIGH_RISK"
    UNKNOWN = "UNKNOWN"


class ConsequenceAssessment(BaseModel):
    action_id: str
    action_type: str
    title: str
    risk_level: RiskLevel
    permission_level: PermissionLevel
    affected_components: list[str]
    dependencies_checked: list[str]
    possible_side_effects: list[str]
    reversible: bool
    rollback_strategy: str
    dry_run_supported: bool
    user_explanation: str
    outcome_summary: str = Field(
        default="No known material consequences detected in the checks performed."
    )
    disclaimer: str = (
        "Risk assessment is not a guarantee. Unexpected hardware, driver, or OS interactions are always possible."
    )


_ACTION_PROFILES: dict[str, dict[str, object]] = {
    "rerun_camera_readonly_probe": {
        "risk": RiskLevel.LOW,
        "perm": PermissionLevel.P2_INSPECT_LOCAL,
        "affected": ["Read-only camera PnP/service/event queries"],
        "deps": ["Windows CIM/WMI", "Event Log service"],
        "side_effects": ["Brief CPU/I/O spike during log query; no settings or files modified."],
        "reversible": True,
        "rollback": "Not required (read-only operation).",
        "dry_run": True,
        "summary": "No known material consequences detected in the checks performed.",
        "explanation": (
            "Re-running read-only camera diagnostics inspects device status, services, and logs without changing your computer."
        ),
    },
    "flush_dns_cache": {
        "risk": RiskLevel.LOW,
        "perm": PermissionLevel.P5_EXECUTE_SYSTEM,
        "affected": ["Windows DNS Resolver Cache"],
        "deps": ["DNS Client service (Dnscache)"],
        "side_effects": [
            "First requests to websites may be slightly slower while DNS entries re-resolve.",
            "No personal files, drivers, or saved Wi-Fi credentials are targeted.",
        ],
        "reversible": True,
        "rollback": "Automatic: Windows rebuilds the DNS cache dynamically on subsequent lookups.",
        "dry_run": True,
        "summary": "No known material consequences detected in the checks performed.",
        "explanation": (
            "Clearing the DNS cache can resolve stale hostname errors. Websites may resolve slightly slower for a few seconds afterwards."
        ),
    },
    "open_camera_privacy_settings": {
        "risk": RiskLevel.LOW,
        "perm": PermissionLevel.P4_MODIFY_FILES_SETTINGS,
        "affected": ["Windows Settings UI (ms-settings:privacy-webcam)"],
        "deps": ["Windows Shell / Settings app"],
        "side_effects": ["Opens the Windows Camera privacy settings page for manual review."],
        "reversible": True,
        "rollback": "Close the Settings window.",
        "dry_run": True,
        "summary": "No known material consequences detected in the checks performed.",
        "explanation": (
            "Opens Windows Camera privacy settings so you can review or toggle camera permissions yourself safely."
        ),
    },
    "restart_frameserver_guidance": {
        "risk": RiskLevel.MODERATE,
        "perm": PermissionLevel.P5_EXECUTE_SYSTEM,
        "affected": ["Windows Camera Frame Server (FrameServer)", "Active webcam streams"],
        "deps": ["Windows Camera", "Browser/video-conferencing apps using the camera"],
        "side_effects": [
            "Any active video call or camera app will temporarily disconnect.",
            "Requires Administrator privileges on Windows; AURA v0.1 prepares the exact reviewed plan without forcing elevation.",
        ],
        "reversible": True,
        "rollback": "Restarting the service restores normal operation if the underlying driver is healthy.",
        "dry_run": True,
        "summary": "Possible temporary interruption to active camera applications.",
        "explanation": (
            "Restarting the Camera Frame Server may clear a stuck camera stream, but any app currently using the camera will briefly disconnect."
        ),
    },
    "driver_update_guidance": {
        "risk": RiskLevel.HIGH,
        "perm": PermissionLevel.P5_EXECUTE_SYSTEM,
        "affected": ["Camera kernel driver", "USB/I2C imaging stack"],
        "deps": ["PnP Manager", "OEM HP Victus firmware/BIOS", "Windows Camera Frame Server"],
        "side_effects": [
            "Camera may become temporarily unavailable during installation.",
            "A system reboot may be required.",
            "Incompatible driver packages can worsen stability; always create a restore point and verify OEM hardware ID first.",
        ],
        "reversible": True,
        "rollback": "Roll back driver via Device Manager → Camera → Properties → Driver → Roll Back Driver, or System Restore.",
        "dry_run": True,
        "summary": "High risk / uncertain — automated installation is intentionally blocked in AURA v0.1.",
        "explanation": (
            "Updating a camera driver may fix initialization errors, but requires matching your exact HP Victus hardware ID and a previous driver backup. AURA will not automatically modify kernel drivers."
        ),
    },
}


def assess_action_consequences(action_id: str, action_type: str, title: str) -> ConsequenceAssessment:
    profile = _ACTION_PROFILES.get(action_type)
    if profile is None:
        return ConsequenceAssessment(
            action_id=action_id,
            action_type=action_type,
            title=title,
            risk_level=RiskLevel.UNKNOWN,
            permission_level=PermissionLevel.P5_EXECUTE_SYSTEM,
            affected_components=["Unknown / unprofiled target"],
            dependencies_checked=[],
            possible_side_effects=["Insufficient compatibility and dependency data to assess consequences."],
            reversible=False,
            rollback_strategy="Manual backup required before attempting any unprofiled action.",
            dry_run_supported=True,
            user_explanation=(
                "AURA does not have a verified safety profile for this action and will NOT execute it automatically."
            ),
            outcome_summary="High risk / uncertain — insufficient information.",
        )

    return ConsequenceAssessment(
        action_id=action_id,
        action_type=action_type,
        title=title,
        risk_level=profile["risk"],  # type: ignore[arg-type]
        permission_level=profile["perm"],  # type: ignore[arg-type]
        affected_components=list(profile["affected"]),  # type: ignore[arg-type]
        dependencies_checked=list(profile["deps"]),  # type: ignore[arg-type]
        possible_side_effects=list(profile["side_effects"]),  # type: ignore[arg-type]
        reversible=bool(profile["reversible"]),
        rollback_strategy=str(profile["rollback"]),
        dry_run_supported=bool(profile["dry_run"]),
        user_explanation=str(profile["explanation"]),
        outcome_summary=str(profile["summary"]),
    )
