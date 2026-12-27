"""Universal Diagnostic Engine orchestrating evidence collection, root-cause ranking, and safe action planning."""

from __future__ import annotations

import time
import uuid
from typing import Any

from aura_core.config import Settings
from aura_core.device.windows.camera import collect_camera_diagnostics
from aura_core.device.windows.network import collect_network_diagnostics
from aura_core.device.windows.system_health import collect_system_health
from aura_core.diagnostics.agent_diag import AgentTraceStep, audit_agent_trace
from aura_core.diagnostics.machina import analyze_sensor_telemetry
from aura_core.diagnostics.schemas import (
    ActionPlanItem,
    DiagnosticSession,
    RootCauseHypothesis,
    TimelineEvent,
)
from aura_core.diagnostics.software_diag import run_software_diagnostics
from aura_core.execution.manager import execute_allowlisted_action
from aura_core.memory.store import AuraStore
from aura_core.safety.consequence_engine import assess_action_consequences
from aura_core.schemas.permissions import AuditEntry, PermissionLevel
from aura_core.taxonomy.ontology import RootCauseCategory, classify_problem


def _plan(action_type: str, title: str, description: str) -> ActionPlanItem:
    aid = f"act_{uuid.uuid4().hex[:10]}"
    return ActionPlanItem(
        action_id=aid,
        action_type=action_type,
        title=title,
        description=description,
        consequence=assess_action_consequences(aid, action_type, title),
    )


def _diagnose_camera(evidence: dict[str, Any]) -> tuple[list[RootCauseHypothesis], list[ActionPlanItem]]:
    hyps: list[RootCauseHypothesis] = []
    plans: list[ActionPlanItem] = [
        _plan(
            "rerun_camera_readonly_probe",
            "Re-run read-only camera probe",
            "Collect fresh PnP, driver, service, privacy, and Event Log telemetry without altering system state.",
        ),
        _plan(
            "open_camera_privacy_settings",
            "Inspect Windows Camera Privacy Settings",
            "Opens Windows Settings Camera Privacy page so you can verify permissions directly.",
        ),
    ]
    layers = evidence.get("layers", {})
    pnp_devices = layers.get("pnp_enumeration", {}).get("devices", [])
    drivers = layers.get("drivers", {}).get("drivers", [])
    services = layers.get("services", {}).get("services", [])
    privacy = layers.get("privacy_permissions", {}).get("data", {})
    app_events = layers.get("event_logs", {}).get("application_events", [])
    sys_events = layers.get("event_logs", {}).get("system_events", [])

    if not pnp_devices:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="H1",
                title="Camera not enumerated on PnP/USB bus",
                category=RootCauseCategory.HARDWARE_FAILURE,
                confidence=0.65,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=["Get-PnpDevice returned 0 Camera/Image devices."],
                next_check="Check physical privacy shutter / Fn camera hotkey, BIOS device enablement, and Device Manager hidden devices.",
            )
        )
    else:
        phantom_devs = [
            d for d in pnp_devices if d.get("Present") is False or str(d.get("Problem", "")) in ("45", "CM_PROB_PHANTOM")
        ]
        problem_devs = [
            d
            for d in pnp_devices
            if str(d.get("Status", "")).upper() != "OK"
            or str(d.get("Problem", "CM_PROB_NONE")) not in ("CM_PROB_NONE", "0", "None", "")
        ]
        if phantom_devs:
            hyps.append(
                RootCauseHypothesis(
                    hypothesis_id="H1",
                    title="Camera is disconnected / phantom on USB bus (PnP Problem Code 45)",
                    category=RootCauseCategory.HARDWARE_FAILURE,
                    confidence=0.86,
                    status="SUPPORTED_INDICATOR",
                    supporting_evidence=[
                        f"{d.get('FriendlyName')} ({d.get('InstanceId')}): Status={d.get('Status')}, Problem={d.get('Problem')}, Present={d.get('Present')}"
                        for d in phantom_devs
                    ],
                    next_check=(
                        "Windows sees only a previously-installed record of the camera — it is NOT currently connected on the USB bus. "
                        "Check physical camera kill-switch/shutter, BIOS/UEFI camera enablement, or an intermittent internal display-lid USB cable connection before reinstalling drivers."
                    ),
                )
            )
        elif problem_devs:
            hyps.append(
                RootCauseHypothesis(
                    hypothesis_id="H1",
                    title="Camera device enumerated with PnP error status",
                    category=RootCauseCategory.COMPATIBILITY_ISSUE,
                    confidence=0.72,
                    status="SUPPORTED_INDICATOR",
                    supporting_evidence=[f"{d.get('FriendlyName')}: Status={d.get('Status')}, Problem={d.get('Problem')}" for d in problem_devs],
                    next_check="Inspect signed driver version and matching OEM hardware ID before attempting driver changes.",
                )
            )
            plans.append(
                _plan(
                    "driver_update_guidance",
                    "Review camera driver update / rollback (manual only)",
                    "High-risk kernel driver action: requires matching HP Victus driver backup and manual confirmation.",
                )
            )
        else:
            hyps.append(
                RootCauseHypothesis(
                    hypothesis_id="H1",
                    title="Camera hardware enumeration appears healthy (Status OK)",
                    category=RootCauseCategory.HARDWARE_FAILURE,
                    confidence=0.30,
                    status="RULED_OUT_INDICATOR",
                    supporting_evidence=[f"{d.get('FriendlyName')}: Status={d.get('Status')}" for d in pnp_devices],
                    next_check="Investigate higher layers (services, privacy permissions, FrameServer, or Settings/Camera app crash).",
                )
            )

    if any(str(privacy.get(k, "")).lower() == "deny" for k in ("hklm_consent", "hkcu_consent", "desktop_apps_consent")):
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="H2",
                title="Windows camera privacy permission is set to Deny",
                category=RootCauseCategory.CONFIGURATION_ERROR,
                confidence=0.82,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=[f"Privacy consent store values: {privacy}"],
                next_check="Open Windows Camera Privacy settings and allow access for approved apps.",
            )
        )

    stopped_svcs = [
        s
        for s in services
        if s.get("Name") in ("FrameServer", "camsvc")
        and str(s.get("Status", "")).lower() not in ("running", "4")
    ]
    if stopped_svcs:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="H3",
                title="Required Windows camera service is not running",
                category=RootCauseCategory.DEPENDENCY_FAILURE,
                confidence=0.55,
                status="HYPOTHESIS",
                supporting_evidence=[f"{s.get('Name')}: Status={s.get('Status')}, StartType={s.get('StartType')}" for s in stopped_svcs],
                next_check="Note: FrameServer is often demand-start; confirm whether it fails to start when opening the Camera app.",
            )
        )
        plans.append(
            _plan(
                "restart_frameserver_guidance",
                "Restart FrameServer service (manual Admin review)",
                "Moderate-risk service restart; disconnects active webcam streams.",
            )
        )

    if app_events:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="H4",
                title="Separate application-layer crash/error detected in Event Log",
                category=RootCauseCategory.SOFTWARE_DEFECT,
                confidence=0.68,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=[f"Event {e.get('Id')} ({e.get('ProviderName')}): {str(e.get('Message', ''))[:140]}" for e in app_events[:3]],
                next_check="Do NOT assume Settings app crashes share the same cause as camera stream failure; test with a separate camera app.",
            )
        )

    if sys_events:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="H5",
                title="System / Kernel-PnP camera event detected",
                category=RootCauseCategory.COMPATIBILITY_ISSUE,
                confidence=0.62,
                status="HYPOTHESIS",
                supporting_evidence=[f"System Event {e.get('Id')} ({e.get('ProviderName')}): {str(e.get('Message', ''))[:140]}" for e in sys_events[:2]],
                next_check="Correlate timestamps against recent Windows Updates or BIOS changes.",
            )
        )

    if not drivers and pnp_devices:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="H6",
                title="No signed camera driver metadata returned",
                category=RootCauseCategory.CONFIGURATION_ERROR,
                confidence=0.58,
                status="HYPOTHESIS",
                supporting_evidence=["PnP reported device(s), but Win32_PnPSignedDriver returned empty."],
                next_check="Check Device Manager → Driver details manually.",
            )
        )

    if not hyps:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="H0",
                title="No immediate fault indicators found in read-only inspection",
                category=RootCauseCategory.UNKNOWN_OR_EMERGING,
                confidence=0.25,
                status="UNCONFIRMED",
                supporting_evidence=["Read-only checks returned no obvious PnP error, denied consent, or matching crash events."],
                next_check="Test live video stream in an independent app (e.g., Windows Camera) and inspect physical camera switch.",
            )
        )
    hyps.sort(key=lambda h: h.confidence, reverse=True)
    return hyps, plans


def _diagnose_performance(evidence: dict[str, Any]) -> tuple[list[RootCauseHypothesis], list[ActionPlanItem]]:
    hyps: list[RootCauseHypothesis] = []
    sys_info = evidence.get("system", {})
    gpu = evidence.get("gpu_nvidia") or {}
    ram_used_pct = float(sys_info.get("ram_used_pct") or 0.0)
    ram_free_gb = float(sys_info.get("ram_free_gb") or 99.0)
    cpu_load = float(sys_info.get("cpu_load_pct") or 0.0)
    gpu_temp = gpu.get("temperature_c")
    disks = evidence.get("logical_disks", [])

    if ram_used_pct >= 85.0 or ram_free_gb < 1.5:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="P1",
                title="High RAM pressure / memory exhaustion risk",
                category=RootCauseCategory.RESOURCE_LIMITATION,
                confidence=0.84,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=[f"RAM used: {ram_used_pct}% ({ram_free_gb} GB free of {sys_info.get('ram_total_gb')} GB)."],
                next_check="Review top processes by RAM and close unused apps before running local LLMs.",
            )
        )
    if cpu_load >= 85.0:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="P2",
                title="High CPU utilization / saturation",
                category=RootCauseCategory.CAPACITY_PROBLEM,
                confidence=0.76,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=[f"CPU load: {cpu_load}% at {sys_info.get('cpu_clock_mhz')} MHz."],
                next_check="Identify sustained background CPU processes.",
            )
        )
    if gpu_temp is not None and float(gpu_temp) >= 80.0:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="P3",
                title="Elevated GPU temperature (thermal throttling risk)",
                category=RootCauseCategory.ENVIRONMENTAL_FACTOR,
                confidence=0.75,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=[f"GPU temperature: {gpu_temp}°C at {gpu.get('utilization_pct')}% utilization."],
                next_check="Verify airflow, fan curve, and ambient heat.",
            )
        )
    for d in disks:
        free_gb = float(d.get("FreeGB") or 99.0)
        if free_gb < 10.0:
            hyps.append(
                RootCauseHypothesis(
                    hypothesis_id=f"P_DISK_{d.get('Name')}",
                    title=f"Low free disk space on drive {d.get('Name')}:",
                    category=RootCauseCategory.CAPACITY_PROBLEM,
                    confidence=0.86,
                    status="SUPPORTED_INDICATOR",
                    supporting_evidence=[f"Drive {d.get('Name')}: has only {free_gb} GB free."],
                    next_check="Keep caches, virtual environments, and model weights on drives with ample free space.",
                )
            )
    if not hyps:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="P0",
                title="System resources within nominal snapshot bounds",
                category=RootCauseCategory.UNKNOWN_OR_EMERGING,
                confidence=0.35,
                status="UNCONFIRMED",
                supporting_evidence=["Snapshot did not show RAM/CPU/GPU/disk saturation."],
                next_check="Capture sustained time-series telemetry during the actual slowdown.",
            )
        )
    hyps.sort(key=lambda h: h.confidence, reverse=True)
    return hyps, []


def _diagnose_network(evidence: dict[str, Any]) -> tuple[list[RootCauseHypothesis], list[ActionPlanItem]]:
    hyps: list[RootCauseHypothesis] = []
    plans: list[ActionPlanItem] = []
    dns_probe = evidence.get("dns_probe", {})
    adapters = evidence.get("adapters", [])
    up_adapters = [a for a in adapters if str(a.get("Status", "")).lower() == "up"]

    if adapters and not up_adapters:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="N1",
                title="No active (Up) network adapter detected",
                category=RootCauseCategory.COMMUNICATION_FAILURE,
                confidence=0.82,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=[f"{len(adapters)} adapters present; 0 report Status=Up."],
                next_check="Check Wi-Fi toggle, Airplane Mode, Ethernet cable, or adapter driver.",
            )
        )
    if not dns_probe.get("resolved"):
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="N2",
                title=f"DNS resolution failed for {dns_probe.get('hostname')}",
                category=RootCauseCategory.COMMUNICATION_FAILURE,
                confidence=0.78,
                status="SUPPORTED_INDICATOR",
                supporting_evidence=[str(dns_probe.get("error", "Lookup failed"))],
                next_check="Test flushing Windows DNS cache or switching DNS servers.",
            )
        )
        plans.append(
            _plan(
                "flush_dns_cache",
                "Flush Windows DNS resolver cache",
                "Runs ipconfig /flushdns to clear stale DNS entries. Low risk and automatically rebuilt.",
            )
        )
    if not hyps:
        hyps.append(
            RootCauseHypothesis(
                hypothesis_id="N0",
                title="Adapter & DNS probe succeeded",
                category=RootCauseCategory.UNKNOWN_OR_EMERGING,
                confidence=0.30,
                status="UNCONFIRMED",
                supporting_evidence=[f"DNS {dns_probe.get('hostname')} resolved in {dns_probe.get('latency_ms')} ms."],
                next_check="If a specific site/app fails, investigate TLS/firewall/proxy settings.",
            )
        )
    return hyps, plans


class DiagnosticEngine:
    def __init__(self, *, store: AuraStore, settings: Settings) -> None:
        self.store = store
        self.settings = settings

    def start(
        self,
        *,
        workflow_type: str,
        complaint: str = "",
        payload: dict[str, Any] | None = None,
    ) -> DiagnosticSession:
        start = time.perf_counter()
        data = payload or {}
        wf = workflow_type.lower().strip()
        if wf == "auto":
            cls = classify_problem(complaint)
            wf = cls.recommended_workflow or "system"
            domain_name = cls.primary_domain.name
        else:
            domain_map = {
                "camera": "Computer & Laptop Troubleshooting",
                "performance": "Performance & Resource Efficiency",
                "system": "Operating Systems",
                "network": "Computer Networking",
                "software": "Software Development",
                "agent_trace": "Agentic AI Systems",
                "machina_telemetry": "Industrial & Manufacturing Systems",
            }
            domain_name = domain_map.get(wf, "Operating Systems")

        timeline: list[TimelineEvent] = [
            TimelineEvent(stage="UNDERSTAND", summary=f"Classified request under '{domain_name}' ({wf}).")
        ]
        hypotheses: list[RootCauseHypothesis] = []
        action_plans: list[ActionPlanItem] = []

        if wf == "camera":
            evidence = collect_camera_diagnostics()
            hypotheses, action_plans = _diagnose_camera(evidence)
        elif wf in ("performance", "system"):
            evidence = collect_system_health(
                grid_carbon_intensity_kg_per_kwh=self.settings.grid_carbon_intensity_kg_per_kwh
            )
            hypotheses, action_plans = _diagnose_performance(evidence)
        elif wf == "network":
            target = str(data.get("dns_target") or "example.com")
            evidence = collect_network_diagnostics(dns_target=target)
            hypotheses, action_plans = _diagnose_network(evidence)
        elif wf == "software":
            evidence = run_software_diagnostics(
                code=data.get("code"),
                traceback_text=data.get("traceback_text"),
            )
            findings = (evidence.get("code_analysis") or {}).get("findings", [])
            if findings:
                hypotheses.append(
                    RootCauseHypothesis(
                        hypothesis_id="SW1",
                        title=f"Static analysis detected {len(findings)} code issue(s)",
                        category=RootCauseCategory.SOFTWARE_DEFECT,
                        confidence=0.80,
                        status="SUPPORTED_INDICATOR",
                        supporting_evidence=[str(f.get("message")) for f in findings[:4]],
                        next_check="Review flagged lines and run targeted unit tests after patching.",
                    )
                )
            tb = evidence.get("traceback_analysis")
            if tb:
                hypotheses.append(
                    RootCauseHypothesis(
                        hypothesis_id="SW2",
                        title=f"Traceback exception: {tb.get('exception_type')}",
                        category=RootCauseCategory.SOFTWARE_DEFECT,
                        confidence=0.85,
                        status="SUPPORTED_INDICATOR",
                        supporting_evidence=[str(tb.get("likely_cause_hint"))],
                        next_check=f"Inspect origin frame: {tb.get('origin_frame')}",
                    )
                )
        elif wf == "agent_trace":
            raw_steps = data.get("steps") or []
            steps = [AgentTraceStep.model_validate(s) for s in raw_steps]
            evidence = audit_agent_trace(steps, claimed_completed=bool(data.get("claimed_completed", False)))
            for idx, f in enumerate(evidence.get("findings", []), start=1):
                hypotheses.append(
                    RootCauseHypothesis(
                        hypothesis_id=f"AG{idx}",
                        title=str(f.get("title")),
                        category=RootCauseCategory.DESIGN_LIMITATION,
                        confidence=0.85 if f.get("severity") == "HIGH" else 0.65,
                        status="SUPPORTED_INDICATOR",
                        supporting_evidence=[str(f.get("explanation"))],
                        next_check=str(f.get("recommendation")),
                    )
                )
        elif wf == "machina_telemetry":
            evidence = analyze_sensor_telemetry(
                machine_name=str(data.get("machine_name") or "Unknown Machine"),
                metric_name=str(data.get("metric_name") or "sensor"),
                unit=str(data.get("unit") or "units"),
                values=list(data.get("values") or []),
                timestamps=data.get("timestamps"),
                warning_threshold=data.get("warning_threshold"),
            )
            if evidence.get("anomaly_count", 0) > 0:
                hypotheses.append(
                    RootCauseHypothesis(
                        hypothesis_id="M1",
                        title=f"Detected {evidence['anomaly_count']} anomalous sensor reading(s)",
                        category=RootCauseCategory.COMPONENT_DEGRADATION,
                        confidence=0.68,
                        status="HYPOTHESIS",
                        supporting_evidence=[str(evidence.get("crossing_estimate") or evidence.get("status"))],
                        next_check="Verify sensor calibration and operating load before scheduling maintenance.",
                    )
                )
        else:
            raise ValueError(f"Unsupported diagnostic workflow_type: {wf}")

        timeline.append(
            TimelineEvent(
                stage="COLLECT_EVIDENCE",
                summary=f"Completed read-only '{wf}' evidence collection.",
            )
        )
        timeline.append(
            TimelineEvent(
                stage="DIAGNOSE",
                summary=f"Generated {len(hypotheses)} ranked hypothesis item(s) and {len(action_plans)} action plan(s).",
            )
        )

        status = "AWAITING_APPROVAL" if action_plans else "DIAGNOSED"
        session = DiagnosticSession(
            session_id=f"diag_{uuid.uuid4().hex[:12]}",
            domain=domain_name,
            workflow_type=wf,
            complaint=complaint or f"Run {wf} diagnostic",
            status=status,
            evidence=evidence,
            hypotheses=hypotheses,
            action_plans=action_plans,
            timeline=timeline,
            latency_ms=round((time.perf_counter() - start) * 1000.0, 2),
        )
        self.store.save_diagnostic(session)
        self.store.save_audit(
            AuditEntry(
                audit_id=f"aud_{uuid.uuid4().hex[:12]}",
                permission_level=PermissionLevel.P2_INSPECT_LOCAL if wf in ("camera", "performance", "system", "network") else PermissionLevel.P1_READ_SUPPLIED,
                action=f"diagnostics.{wf}",
                purpose=f"Read-only diagnostic session ({domain_name})",
                affected_system=wf,
                decision="ALLOWED",
                outcome="SUCCESS",
                details={"session_id": session.session_id, "hypotheses": len(hypotheses)},
            )
        )
        return session

    def approve_action(self, session_id: str, action_id: str, *, approved: bool) -> DiagnosticSession:
        session = self.store.get_diagnostic(session_id)
        if session is None:
            raise KeyError(f"Diagnostic session '{session_id}' not found.")
        target = next((a for a in session.action_plans if a.action_id == action_id), None)
        if target is None:
            raise KeyError(f"Action '{action_id}' not found in session '{session_id}'.")

        from datetime import datetime, timezone

        target.approval_status = "APPROVED" if approved else "REJECTED"
        target.approved_at = datetime.now(timezone.utc)
        session.updated_at = target.approved_at
        session.timeline.append(
            TimelineEvent(
                stage="PERMISSION",
                summary=f"User {'APPROVED' if approved else 'REJECTED'} action '{target.title}'.",
                details={"action_id": action_id, "risk_level": target.consequence.risk_level.value},
            )
        )
        self.store.save_diagnostic(session)
        self.store.save_audit(
            AuditEntry(
                audit_id=f"aud_{uuid.uuid4().hex[:12]}",
                permission_level=target.consequence.permission_level,
                action=f"action.approval.{target.action_type}",
                purpose=target.title,
                affected_system=session.workflow_type,
                decision="ALLOWED" if approved else "DENIED",
                outcome="RECORDED",
                details={"session_id": session_id, "action_id": action_id},
            )
        )
        return session

    def execute_action(self, session_id: str, action_id: str, *, dry_run: bool = True) -> DiagnosticSession:
        session = self.store.get_diagnostic(session_id)
        if session is None:
            raise KeyError(f"Diagnostic session '{session_id}' not found.")
        target = next((a for a in session.action_plans if a.action_id == action_id), None)
        if target is None:
            raise KeyError(f"Action '{action_id}' not found in session '{session_id}'.")

        if not dry_run and target.approval_status != "APPROVED":
            raise PermissionError("Real execution requires explicit prior approval (approved=true).")

        from datetime import datetime, timezone

        res = execute_allowlisted_action(target.action_type, dry_run=dry_run)
        target.execution_result = res
        target.executed_at = datetime.now(timezone.utc)
        if res.get("executed"):
            target.approval_status = "EXECUTED"
            session.status = "EXECUTED"
        session.updated_at = target.executed_at
        session.timeline.append(
            TimelineEvent(
                stage="EXECUTE" if not dry_run else "DRY_RUN",
                summary=f"{target.title}: {res.get('status')}",
                details=res,
            )
        )
        self.store.save_diagnostic(session)
        self.store.save_audit(
            AuditEntry(
                audit_id=f"aud_{uuid.uuid4().hex[:12]}",
                permission_level=target.consequence.permission_level,
                action=f"action.execute.{target.action_type}",
                purpose=target.title,
                affected_system=session.workflow_type,
                decision="DRY_RUN" if dry_run else "ALLOWED",
                outcome=str(res.get("status")),
                details={"session_id": session_id, "action_id": action_id, "dry_run": dry_run},
            )
        )
        return session

    def rollback_action(self, session_id: str, action_id: str) -> DiagnosticSession:
        session = self.store.get_diagnostic(session_id)
        if session is None:
            raise KeyError(f"Diagnostic session '{session_id}' not found.")
        target = next((a for a in session.action_plans if a.action_id == action_id), None)
        if target is None:
            raise KeyError(f"Action '{action_id}' not found in session '{session_id}'.")

        from datetime import datetime, timezone

        target.approval_status = "ROLLED_BACK"
        session.status = "ROLLED_BACK"
        session.updated_at = datetime.now(timezone.utc)
        session.timeline.append(
            TimelineEvent(
                stage="ROLLBACK",
                summary=f"Rollback recorded for '{target.title}': {target.consequence.rollback_strategy}",
                details={"action_id": action_id},
            )
        )
        self.store.save_diagnostic(session)
        return session

    def cancel(self, session_id: str) -> DiagnosticSession:
        session = self.store.get_diagnostic(session_id)
        if session is None:
            raise KeyError(f"Diagnostic session '{session_id}' not found.")
        from datetime import datetime, timezone

        session.status = "CANCELLED"
        session.updated_at = datetime.now(timezone.utc)
        session.timeline.append(TimelineEvent(stage="CANCELLED", summary="Diagnostic session cancelled by user."))
        self.store.save_diagnostic(session)
        return session
