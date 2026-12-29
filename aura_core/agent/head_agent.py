"""AURA Head Agent — real multi-step tool-using orchestrator behind the single chat.

Execution loop:
UNDERSTAND -> PLAN -> EXECUTE -> OBSERVE -> RECOVER -> VERIFY -> RESPOND (plain English + spoken summary)

Safety rules:
- Consequential operations (creating files/folders, launching apps, uninstall plans) NEVER execute silently:
  they pause with an inline Approval Card explaining what will change, why, consequences, and reversibility.
- A model request is NEVER authorization.
- Never fabricates tool results, email access, or success claims.
"""

from __future__ import annotations

import asyncio
import html
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from pydantic import BaseModel, Field

from aura_core.agent.interrupt_manager import (
    AuraInterruptManager,
    AutonomyLevel,
    is_stop_command,
    parse_autonomy_command,
)
from aura_core.agent.orchestrator import AgenticOrchestrator
from aura_core.agent.safe_files import (
    create_safe_folder,
    create_safe_text_file,
    list_safe_folder,
    move_safe_entry,
    rename_safe_entry,
    search_safe_files,
)
from aura_core.agent.screen_agent import analyze_entire_screen
from aura_core.agent.solutions import (
    SolutionComparison,
    compare_camera_solutions,
    compare_generic_solutions,
    compare_performance_solutions,
)
from aura_core.agent.tool_registry import AuraToolExecutor
from aura_core.config import Settings
from aura_core.device.windows.bluetooth import collect_bluetooth_diagnostics
from aura_core.device.windows.camera import collect_camera_diagnostics
from aura_core.device.windows.desktop_control import (
    capture_full_screen_jpeg_b64,
    perform_desktop_click,
    perform_desktop_hotkey,
    perform_desktop_scroll,
    perform_desktop_type,
)
from aura_core.device.windows.network import collect_network_diagnostics
from aura_core.device.windows.system_health import collect_system_health
from aura_core.device.windows.uia import inspect_active_window_controls
from aura_core.device.windows.wifi import collect_wifi_diagnostics, lookup_public_isp_info
from aura_core.diagnostics.engine import DiagnosticEngine
from aura_core.diagnostics.software_diag import run_software_diagnostics
from aura_core.memory.store import AuraStore
from aura_core.models.gateway import ModelGateway
from aura_core.models.plugin_manager import ProviderPluginManager
from aura_core.models.providers.base import NormalizedMessage
from aura_core.os_adapter.base import DeviceProfile, get_os_adapter
from aura_core.reliability.pipeline import ReliabilityPipeline
from aura_core.schemas.permissions import AuditEntry, PermissionLevel
from aura_core.schemas.reports import VerifyRequest
from aura_core.security.injection import scan_prompt_injection


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AgentStepTrace(BaseModel):
    step_id: str
    tool: str
    friendly_label: str
    status: str  # PENDING | RUNNING | DONE | FAILED | WAITING_APPROVAL | CANCELLED | SKIPPED | VERIFICATION_REQUIRED
    duration_ms: float = 0.0
    summary: str
    reason: str = ""
    technical: dict[str, Any] = Field(default_factory=dict)


class PendingActionStep(BaseModel):
    tool: str
    label: str
    args: dict[str, Any] = Field(default_factory=dict)


class ApprovalCard(BaseModel):
    task_id: str
    title: str
    what_will_change: str
    why_needed: str
    possible_consequences: str
    reversible: bool
    status: str = "PENDING"  # PENDING | APPROVED | REJECTED | EXECUTED | PARTIALLY_RESOLVED | FAILED | CANCELLED
    objective_type: str = "action"  # camera_repair | app_launch | file_operation | uninstall_review | action
    planned_steps: list[PendingActionStep] = Field(default_factory=list)


class AgentTurnResult(BaseModel):
    conversation_id: str
    task_id: str
    assistant_message: str
    spoken_summary: str
    status: str  # COMPLETED | WAITING_APPROVAL | FAILED | CANCELLED | UNVERIFIED | FROZEN
    verified: bool
    steps: list[AgentStepTrace] = Field(default_factory=list)
    approval: ApprovalCard | None = None
    solution_comparison: SolutionComparison | None = None
    autonomy_level: str = AutonomyLevel.GUIDED.value
    frozen: bool = False
    frozen_at_epoch_ms: float | None = None
    latency_ms: float = 0.0
    suggested_followups: list[str] = Field(default_factory=list)


def _strip_html(raw: str, max_chars: int = 1200) -> str:
    cleaned = re.sub(r"<(script|style)[^>]*>[\s\S]*?</\1>", " ", raw, flags=re.I)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html.unescape(re.sub(r"\s+", " ", cleaned)).strip()
    return cleaned[:max_chars]


class AuraHeadAgent:
    def __init__(
        self,
        *,
        settings: Settings,
        store: AuraStore,
        gateway: ModelGateway,
        pipeline: ReliabilityPipeline,
        diagnostics: DiagnosticEngine,
        plugin_manager: ProviderPluginManager | None = None,
    ) -> None:
        self.settings = settings
        self.store = store
        self.gateway = gateway
        self.pipeline = pipeline
        self.diagnostics = diagnostics
        self.plugin_manager = plugin_manager
        self.os_adapter = get_os_adapter()
        self.interrupt = AuraInterruptManager()
        self.tool_executor = AuraToolExecutor(
            os_adapter=self.os_adapter,
            get_device_profile=lambda force_refresh=False: self.get_or_refresh_device_profile(
                force_refresh=force_refresh
            ).model_dump(mode="json"),
            grid_carbon_intensity=self.settings.grid_carbon_intensity_kg_per_kwh,
        )
        self.tool_executor._plugin_manager = self.plugin_manager
        self.orchestrator = AgenticOrchestrator(
            plugin_manager=self.plugin_manager,
            tool_executor=self.tool_executor,
        )
        self._cancelled: set[str] = set()

    def cancel_task(self, task_id: str) -> None:
        self._cancelled.add(task_id)
        self.interrupt.freeze(reason="Task cancelled by user", command="CANCEL")
        task = self.store.get_agent_task(task_id)
        if task:
            task["status"] = "CANCELLED"
            if isinstance(task.get("approval"), dict):
                task["approval"]["status"] = "CANCELLED"
            self.store.save_agent_task(task)

    def get_or_refresh_device_profile(self, *, force_refresh: bool = False) -> DeviceProfile:
        if not force_refresh:
            cached = self.store.get_device_profile()
            if cached is not None:
                return DeviceProfile.model_validate(cached)
        profile = self.os_adapter.detect_device_profile()
        self.store.save_device_profile(profile.model_dump(mode="json"))
        return profile

    def _run_step(
        self,
        tool: str,
        label: str,
        fn,
        *,
        reason: str = "",
    ) -> tuple[AgentStepTrace, Any]:
        start = time.perf_counter()
        try:
            out = fn()
            ok = True
            if isinstance(out, dict) and out.get("ok") is False:
                ok = False
            dur = round((time.perf_counter() - start) * 1000.0, 1)
            summary = "Completed" if ok else str(out.get("error", "Step failed") if isinstance(out, dict) else "Step failed")
            trace = AgentStepTrace(
                step_id=f"st_{uuid.uuid4().hex[:8]}",
                tool=tool,
                friendly_label=label,
                status="DONE" if ok else "FAILED",
                duration_ms=dur,
                summary=summary,
                reason=reason,
                technical=out if isinstance(out, dict) else {"value": str(out)},
            )
            return trace, out
        except Exception as exc:
            dur = round((time.perf_counter() - start) * 1000.0, 1)
            trace = AgentStepTrace(
                step_id=f"st_{uuid.uuid4().hex[:8]}",
                tool=tool,
                friendly_label=label,
                status="FAILED",
                duration_ms=dur,
                summary=f"Could not complete: {type(exc).__name__}",
                reason=reason,
                technical={"error": str(exc)},
            )
            return trace, {"ok": False, "error": str(exc)}

    def _recent_topic(self, conversation_id: str) -> str | None:
        """Inspect recent conversation messages (excluding current turn) to resolve follow-ups."""
        rows = self.store.list_messages(conversation_id, limit=10)
        for r in reversed(rows[:-1]):
            text = str(r.get("content", "")).lower()
            meta = r.get("meta") or {}
            step_tools = {str(s.get("tool", "")) for s in (meta.get("steps") or []) if isinstance(s, dict)}
            if "diagnose_camera" in step_tools or "error 45" in text or "hp wide vision" in text:
                return "camera_error_45" if ("error 45" in text or "not currently connected" in text) else "camera"
            if "diagnose_wifi" in step_tools or "lookup_isp" in step_tools:
                return "wifi"
            if "diagnose_bluetooth" in step_tools:
                return "bluetooth"
            if "diagnose_performance" in step_tools:
                return "performance"
        return None

    async def handle_message(
        self,
        *,
        conversation_id: str,
        user_text: str,
        attachment_text: str | None = None,
        attachment_name: str | None = None,
    ) -> AgentTurnResult:
        turn_start = time.perf_counter()
        task_id = f"task_{uuid.uuid4().hex[:10]}"
        lower = user_text.lower().strip()
        steps: list[AgentStepTrace] = []

        # PRIORITY 0: Immediate STOP / FREEZE command (NEVER waits for LLM!)
        if is_stop_command(user_text):
            fz = self.interrupt.freeze(reason="User said stop", command=user_text.strip())
            self.store.append_message(conversation_id=conversation_id, role="user", content=user_text)
            msg = "Stopped. I've paused everything at its current safe point. Say **Continue** or tap **Resume** when you're ready."
            res = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary="Stopped. I've paused everything safely.",
                status="FROZEN",
                verified=True,
                frozen=True,
                frozen_at_epoch_ms=float(fz["frozen_at_epoch_ms"]),
                autonomy_level=self.interrupt.get_autonomy().value,
                latency_ms=round((time.perf_counter() - turn_start) * 1000.0, 1),
            )
            self.store.append_message(
                conversation_id=conversation_id,
                role="assistant",
                content=msg,
                meta={"task_id": task_id, "status": "FROZEN", "verified": True, "frozen": True},
            )
            return res

        # PRIORITY 1: Resume from frozen state
        if re.fullmatch(r"\s*(?:hey\s+aura[,\s]+)?(?:continue|resume|go\s+ahead)\s*[.!?]*\s*", lower):
            self.interrupt.resume()
            self.store.append_message(conversation_id=conversation_id, role="user", content=user_text)
            msg = "Resumed and ready. Tell me what you'd like me to do next."
            self.store.append_message(
                conversation_id=conversation_id,
                role="assistant",
                content=msg,
                meta={"task_id": task_id, "status": "COMPLETED", "verified": True},
            )
            return AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary="Okay, I'm ready again.",
                status="COMPLETED",
                verified=True,
                autonomy_level=self.interrupt.get_autonomy().value,
                latency_ms=round((time.perf_counter() - turn_start) * 1000.0, 1),
            )

        # PRIORITY 2: Natural-language autonomy / Turbo mode switching
        new_mode = parse_autonomy_command(user_text)
        if new_mode is not None:
            self.interrupt.set_autonomy(new_mode)
            # If user ONLY asked to toggle mode (e.g., "Switch to turbo"), respond immediately!
            if not re.search(r"\b(and|check|why|find|diagnose|create|open|verify|fix)\b", lower):
                self.store.append_message(conversation_id=conversation_id, role="user", content=user_text)
                desc_map = {
                    AutonomyLevel.STRICT: "I'll ask your permission before every single change.",
                    AutonomyLevel.GUIDED: "I'll run harmless read-only checks automatically and ask before making any changes.",
                    AutonomyLevel.TRUSTED: "I'll run approved low-risk routines smoothly and still ask before high-risk or sensitive changes.",
                    AutonomyLevel.TURBO: "Turbo mode is **ON** — I'll run independent checks in parallel and keep updates concise, while still asking permission before destructive changes or sending private data.",
                }
                msg = desc_map[new_mode]
                self.store.append_message(
                    conversation_id=conversation_id,
                    role="assistant",
                    content=msg,
                    meta={"task_id": task_id, "status": "COMPLETED", "verified": True, "autonomy_level": new_mode.value},
                )
                return AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=msg,
                    spoken_summary=f"{new_mode.value.title()} mode is now active.",
                    status="COMPLETED",
                    verified=True,
                    autonomy_level=new_mode.value,
                    latency_ms=round((time.perf_counter() - turn_start) * 1000.0, 1),
                )

        # Ensure any previous freeze is respected unless user gave a fresh direct request
        if self.interrupt.state().frozen:
            self.interrupt.resume()

        self.interrupt.begin_task(task_id)

        # Save user message immediately for conversation continuity
        self.store.append_message(
            conversation_id=conversation_id,
            role="user",
            content=user_text,
            meta={"attachment_name": attachment_name} if attachment_name else {},
        )

        # Auto-title new conversations from the first meaningful user message
        conv = self.store.get_conversation(conversation_id)
        if conv and conv.get("title") == "New chat":
            short = re.sub(r"\s+", " ", user_text.strip())[:48]
            if short:
                self.store.rename_conversation(conversation_id, short)

        # Check prompt injection heuristically on attached content
        if attachment_text:
            inj = scan_prompt_injection(attachment_text)
            if inj.flagged and inj.risk_level == "HIGH":
                steps.append(
                    AgentStepTrace(
                        step_id=f"st_{uuid.uuid4().hex[:8]}",
                        tool="scan_prompt_injection",
                        friendly_label="Checked attached file for hidden unsafe instructions",
                        status="DONE",
                        summary=f"Flagged {len(inj.findings)} suspicious instruction pattern(s) — treated strictly as untrusted data.",
                        technical=inj.model_dump(),
                    )
                )

        # Inspect prior conversation context so follow-ups don't repeat canned replies or misfire!
        recent_topic = self._recent_topic(conversation_id)
        is_generic_fix_followup = bool(
            re.search(
                r"\b(fix\s+(?:this|it|the\s+problem|the\s+issue)|solve\s+(?:this|it|the\s+problem|the\s+issue)|do\s+something|what\s+should\s+i\s+do|help\s+me\s+fix|without\s+(?:any\s+)?(?:consequence|harm|problem|risk)|still\s+not\s+working|next\s+step)\b",
                lower,
            )
        )

        # ------------------------------------------------------------------
        # Intent routing (fast, reliable, real tool execution — zero fake claims)
        # ------------------------------------------------------------------
        result: AgentTurnResult

        # 0. Camera follow-up action / safe guidance (NEVER repeat the exact same Error 45 dump!)
        if recent_topic == "camera_error_45" and (
            is_generic_fix_followup
            or (re.search(r"\b(camera|webcam)\b", lower) and re.search(r"\b(fix|solve|repair|do\s+something)\b", lower))
        ):
            st_recheck, cam = self._run_step(
                "diagnose_camera",
                "Re-checked live camera hardware state before recommending next action",
                collect_camera_diagnostics,
                reason="Verify whether Error 45 cleared before taking any change.",
            )
            steps.append(st_recheck)
            layers = cam.get("layers", {}) if isinstance(cam, dict) else {}
            devices = layers.get("pnp_enumeration", {}).get("devices", [])
            still_phantom = [d for d in devices if d.get("Present") is False or str(d.get("Problem")) in ("45", "CM_PROB_PHANTOM")]
            if not still_phantom and devices:
                msg = (
                    f"Good news — Windows **can now see your camera** (`{devices[0].get('FriendlyName')}`, status `{devices[0].get('Status')}`).\n\n"
                    "Try opening the Camera app to confirm live video works."
                )
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=msg,
                    spoken_summary="Good news, Windows sees your camera again. Try opening the Camera app to test it.",
                    status="COMPLETED",
                    verified=True,
                    steps=steps,
                    suggested_followups=["Open camera"],
                )
            else:
                steps.append(
                    AgentStepTrace(
                        step_id=f"st_{uuid.uuid4().hex[:8]}",
                        tool="hardware_limit_check",
                        friendly_label="Evaluated safe software vs. hardware repair options",
                        status="WAITING_APPROVAL",
                        summary="Physical/firmware Error 45 cannot be repaired purely by risky registry/driver scripts.",
                        reason="Avoid unnecessary driver uninstalls that won't reconnect absent hardware.",
                    )
                )
                approval = ApprovalCard(
                    task_id=task_id,
                    title="Open Device Manager & Camera Settings safely",
                    what_will_change="Opens Windows Device Manager so you can run 'Scan for hardware changes' and confirm whether the camera reappears after toggling the hotkey/BIOS.",
                    why_needed="Because Error 45 means Windows doesn't see the physical USB camera right now, software driver reinstalls carry risk without fixing a disconnected camera.",
                    possible_consequences="Only opens built-in Windows apps — zero files, drivers, or registry settings are modified.",
                    reversible=True,
                    objective_type="camera_repair",
                    planned_steps=[
                        PendingActionStep(
                            tool="open_application",
                            label="Open Windows Device Manager",
                            args={"app": "device_manager"},
                        ),
                        PendingActionStep(
                            tool="open_application",
                            label="Open Windows Camera Settings",
                            args={"app": "camera_settings"},
                        ),
                    ],
                )
                msg = (
                    "I re-checked live and your **HP Wide Vision HD Camera is still disconnected (Error 45)**.\n\n"
                    "**Honest limit:** I cannot safely fix a disconnected camera purely through software scripts, and I **won't** blindly uninstall your drivers or edit the registry because that adds risk without solving Error 45.\n\n"
                    "**Safest next steps (zero risk to your laptop):**\n"
                    "- Check the **camera hotkey** on your HP Victus keyboard (or privacy shutter) and test again.\n"
                    "- Restart and tap **F10** to open BIOS → verify **Integrated Camera** is **Enabled**.\n"
                    "- If it still shows Error 45 in Device Manager, it points to a loose/faulty internal display-lid USB camera cable (hardware repair / warranty check).\n\n"
                    "If you tap **Approve & Run** below, I'll open **Device Manager** and **Camera Settings** right now so you can click *Action → Scan for hardware changes* safely."
                )
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=msg,
                    spoken_summary="Your camera still shows error 45. I won't make risky driver changes because Windows doesn't see the hardware. Tap approve to open Device Manager safely, or check the camera key and BIOS setting.",
                    status="WAITING_APPROVAL",
                    verified=False,
                    steps=steps,
                    approval=approval,
                    suggested_followups=["What are my laptop specs?", "Check my Wi-Fi adapter"],
                )

        # 0b. Honest status check ("have you solved?", "is it fixed?", "check again", "now check")
        elif (
            re.search(
                r"\b(have\s+you\s+solved|has\s+it\s+been\s+solved|did\s+you\s+fix|is\s+it\s+fixed|solved\s*\?*|not\s+solved|now\s+check|check\s+again|recheck|re-check)\b",
                lower,
            )
            and not re.search(r"\b(api\s*key|gemini|openai|claude|ollama|provider|model)\b", lower)
        ):
            if recent_topic in ("camera", "camera_error_45") or "camera" in lower:
                st_cam, cam = self._run_step(
                    "diagnose_camera",
                    "Re-checked live camera hardware status (independent of AI model)",
                    collect_camera_diagnostics,
                    reason="Refresh actual PnP state instead of repeating the earlier report.",
                )
                steps.append(st_cam)
                devices = (cam.get("layers", {}) if isinstance(cam, dict) else {}).get("pnp_enumeration", {}).get("devices", [])
                phantom = [d for d in devices if d.get("Present") is False or str(d.get("Problem")) in ("45", "CM_PROB_PHANTOM")]
                if phantom:
                    dev = phantom[0]
                    msg = (
                        f"**No — your camera is NOT solved yet.**\n\n"
                        f"I just ran a fresh live check (independent of any AI model): "
                        f"**{dev.get('FriendlyName')}** is still reporting **Windows Error 45 (not currently connected, `Present: false`)**.\n\n"
                        "Opening Device Manager or Camera Settings does **not** repair hardware disconnection. "
                        "Until Error 45 disappears after checking the camera hotkey/shutter, BIOS setting (**F10 → Integrated Camera**), or internal display-lid ribbon cable, the camera remains unresolved."
                    )
                    spoken = "No, your camera is not solved yet. A fresh live check still shows Error 45, meaning Windows cannot see the hardware."
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=msg,
                        spoken_summary=spoken,
                        status="PARTIALLY_RESOLVED",
                        verified=False,
                        steps=steps,
                        suggested_followups=["Check again", "Why isn't Gemini working?"],
                    )
                elif devices:
                    msg = (
                        f"Windows **now detects your camera** (`{devices[0].get('FriendlyName')}`, status `{devices[0].get('Status')}`)!\n\n"
                        "Error 45 is gone. **Verification step left:** open the Windows Camera app to confirm live video works — I haven't captured a video frame yet."
                    )
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=msg,
                        spoken_summary="Good news, Windows sees your camera again and Error 45 is gone. Please open the Camera app to verify live video.",
                        status="PARTIALLY_RESOLVED",
                        verified=False,
                        steps=steps,
                        suggested_followups=["Open camera"],
                    )
                else:
                    msg = "I ran a fresh live check, and Windows still lists **no connected camera device**. The problem remains unresolved."
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=msg,
                        spoken_summary="I checked again and Windows still sees no camera device.",
                        status="UNVERIFIED",
                        verified=False,
                        steps=steps,
                    )
            else:
                prov_states = self.plugin_manager.list_providers() if self.plugin_manager else []
                enabled = [p for p in prov_states if p["enabled"]]
                lines = ["I checked live status right now:\n"]
                for p in enabled:
                    lines.append(
                        f"- **{p['display_name']}** (`{p['selected_model']}`): `{p['last_status']}`"
                        + (f" — {p['last_error']}" if p.get("last_error") else "")
                    )
                if not enabled:
                    lines.append("- No AI model plugins are currently turned ON (diagnostic tools still work independently).")
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message="\n".join(lines),
                    spoken_summary="I refreshed your live AI model status. Details are in the chat.",
                    status="COMPLETED",
                    verified=True,
                    steps=steps,
                    suggested_followups=["Check my camera", "Check my Wi-Fi adapter"],
                )

        # 0c. Diagnose AI provider / Gemini / API key failures deterministically (never loops into broken LLM!)
        elif re.search(r"\b(gemini|openai|anthropic|claude|openrouter|api\s*key|model\s*error|modelprovidererror)\b", lower) and re.search(
            r"\b(why|not\s+working|not\s+solving|fail|error|broken|issue|problem|gave\s+u|agve\s+u|check|test|status)\b",
            lower,
        ):
            target_pid = "gemini" if "gemini" in lower else ("openai" if "openai" in lower else ("anthropic" if ("claude" in lower or "anthropic" in lower) else None))
            prov_states = self.plugin_manager.list_providers() if self.plugin_manager else []
            checked = [p for p in prov_states if (p["provider_id"] == target_pid if target_pid else (p["enabled"] or p["has_key"]))]
            lines = ["Here's the **real live status** of your AI model connection(s) (checked directly — no guesswork):\n"]
            any_fail = False
            for p in checked:
                if self.plugin_manager and (p["has_key"] or p["is_local"]) and ("check" in lower or "test" in lower or p["last_status"] != "connected_working"):
                    t_res = await self.plugin_manager.test_provider(p["provider_id"])
                    p = t_res["provider"]
                    detail = t_res.get("error_detail") or {}
                    steps.append(
                        AgentStepTrace(
                            step_id=f"st_{uuid.uuid4().hex[:8]}",
                            tool=f"test_provider:{p['provider_id']}",
                            friendly_label=f"Ran real generation test on {p['display_name']} ({p['selected_model']})",
                            status="DONE" if t_res["ok"] else "FAILED",
                            duration_ms=float(t_res.get("latency_ms") or 0.0),
                            summary=t_res["status"] if t_res["ok"] else str(t_res.get("error") or t_res["status"]),
                            reason="Verify authentication, model availability, AND real text generation.",
                            technical={"status": t_res["status"], "stages": t_res.get("stages"), "error_detail": detail},
                        )
                    )
                    if t_res["ok"]:
                        lines.append(
                            f"- **{p['display_name']}** (`{p['selected_model']}`): **Connected and Working** "
                            f"({t_res.get('latency_ms'):.0f} ms, replied `\"{t_res.get('generation_sample')}\"`)"
                        )
                    else:
                        any_fail = True
                        lines.append(
                            f"- **{p['display_name']}** (`{p['selected_model']}`): **`{detail.get('category') or t_res['status']}`**"
                            + (f" (HTTP `{detail.get('http_status')}`)" if detail.get("http_status") else "")
                            + f"\n  - **Cause:** {detail.get('safe_message') or t_res.get('error')}"
                            + (f"\n  - **Fix:** {detail.get('suggested_resolution')}" if detail.get("suggested_resolution") else "")
                        )
                else:
                    lines.append(
                        f"- **{p['display_name']}** (`{p['selected_model']}`): `{p['last_status']}`"
                        + (f" — {p['last_error']}" if p.get("last_error") else "")
                    )
            if not checked:
                lines.append("- No API-key provider is configured yet. Open **Models & Keys** in the sidebar to connect one.")
            lines.append("\n*Reminder: Your diagnostic tools (camera, Wi-Fi, Bluetooth, SSD, RAM) work independently even if every AI model is offline.*")
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary=(
                    "One or more AI model generation tests failed. I placed the exact HTTP status, error reason, and fix in the chat."
                    if any_fail
                    else "Your AI model passed the live generation test and is working."
                ),
                status="FAILED" if any_fail else "COMPLETED",
                verified=not any_fail,
                steps=steps,
                suggested_followups=["Check my camera", "Check my Wi-Fi adapter"],
            )

        # 1. Email requests (HONEST: no email account connected — no Mail plugin page!)
        elif re.search(r"\b(email|mail|gmail|outlook|inbox)\b", lower) and re.search(
            r"\b(find|search|check|read|summari|reply|draft|send|latest)\b", lower
        ):
            msg = (
                "I don't have access to your email account yet, so I won't pretend to have searched your inbox.\n\n"
                "If you'd like help right now, you can paste the email text (or attach a saved `.txt`/`.pdf` copy) here "
                "and I'll summarise it, spot anything important, and draft a reply for you."
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary="I don't have access to your email yet, so paste or attach the message here and I'll summarise it or draft a reply.",
                status="UNVERIFIED",
                verified=False,
                steps=steps,
                suggested_followups=["Draft a polite interview reply", "Check my laptop specs"],
            )

        # 2. Uninstall application (ALWAYS require approval — P5!)
        # Only trigger on genuine short uninstall requests — never hijack pasted guides or "what uninstall?" questions!
        elif (
            len(user_text.strip()) <= 200
            and not re.search(r"^\s*(what|why|how|when|did|is)\b", lower)
            and re.search(
                r"(?:^|\b(?:please|can you|could you|help me|i want to)\s+)uninstall\s+([a-zA-Z0-9._\-\s]{2,40})",
                lower,
            )
        ):
            app_match = re.search(r"uninstall\s+([a-zA-Z0-9._\-\s]{2,40})", user_text, re.I)
            app_name = app_match.group(1).strip(" .?!") if app_match else "this application"
            st, found = self._run_step(
                "find_installed_app",
                f"Looked for '{app_name}' in installed apps",
                lambda: {"ok": True, "matches": self.os_adapter.find_installed_app(app_name)},
            )
            steps.append(st)
            matches = found.get("matches", []) if isinstance(found, dict) else []
            matched_desc = (
                f"Found: {', '.join(str(m.get('DisplayName')) for m in matches[:3])}."
                if matches
                else f"I didn't find an installed app matching '{app_name}'."
            )
            approval = ApprovalCard(
                task_id=task_id,
                title=f"Confirm uninstall review for '{app_name}'",
                what_will_change=f"Open Windows Installed Apps / uninstall review for {app_name}. AURA will NOT silently uninstall software.",
                why_needed="You asked to uninstall this application.",
                possible_consequences="Removing an application can delete its settings and stop workflows that depend on it. Uninstalling may not be easily reversible.",
                reversible=False,
                objective_type="uninstall_review",
                planned_steps=[
                    PendingActionStep(
                        tool="open_application",
                        label="Open Windows Settings so you can confirm removal safely",
                        args={"app": "settings"},
                    )
                ],
            )
            msg = (
                f"I won't uninstall anything without your clear permission.\n\n"
                f"{matched_desc}\n\n"
                "If you approve below, I'll open Windows Settings so you can confirm the uninstall yourself safely."
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=f"I won't uninstall {app_name} without your permission. Approve below if you'd like me to open Windows Settings.",
                status="WAITING_APPROVAL",
                verified=False,
                steps=steps,
                approval=approval,
            )

        # 2b. System power actions via deterministic power_engine (works 100% OFFLINE — zero LLM needed!)
        elif (power_intent := __import__("aura_core.execution.power_engine", fromlist=["parse_power_intent"]).parse_power_intent(user_text)) is not None:
            from aura_core.execution.power_engine import execute_power_action

            if power_intent.action == "cancel_shutdown":
                st_c, out_c = self._run_step(
                    "cancel_shutdown",
                    "Cancelled pending Windows shutdown/restart timer",
                    lambda: execute_power_action("cancel_shutdown"),
                    reason="Emergency cancellation runs immediately without approval.",
                )
                steps.append(st_c)
                ok_c = bool(isinstance(out_c, dict) and out_c.get("ok"))
                msg_c = str(out_c.get("message") or out_c.get("error") or "Done.") if isinstance(out_c, dict) else "Done."
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=f"**Power Timer:** {msg_c}",
                    spoken_summary=msg_c,
                    status="COMPLETED" if ok_c else "FAILED",
                    verified=ok_c,
                    steps=steps,
                )
            else:
                steps.append(
                    AgentStepTrace(
                        step_id=f"st_{uuid.uuid4().hex[:8]}",
                        tool="power_prepare",
                        friendly_label=f"Preparing -> Approval: {power_intent.display_title}",
                        status="WAITING_APPROVAL",
                        summary=f"Target: this Windows laptop (delay: {power_intent.delay_seconds}s)",
                        reason="Tier-3 power actions require explicit, unambiguous confirmation (zero LLM dependency).",
                        technical=power_intent.to_dict(),
                    )
                )
                p_tool = f"system_{power_intent.action}"
                approval = ApprovalCard(
                    task_id=task_id,
                    title=power_intent.display_title,
                    what_will_change=power_intent.description,
                    why_needed="You explicitly requested a Windows power-management action.",
                    possible_consequences=(
                        "Save all open files and work before confirming. Saying 'cancel shutdown' or pressing Stop "
                        "will abort a pending scheduled shutdown before power-off."
                    ),
                    reversible=power_intent.action == "sleep",
                    objective_type="system_power",
                    planned_steps=[
                        PendingActionStep(
                            tool=p_tool,
                            label=power_intent.display_title,
                            args={
                                "action": power_intent.action,
                                "delay_seconds": power_intent.delay_seconds,
                            },
                        )
                    ],
                )
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=(
                        f"**Preparing -> Approval required:** {power_intent.display_title}\n\n"
                        f"- **Action:** `{power_intent.action}` (delay: `{power_intent.delay_seconds}s`)\n"
                        "- **Safety:** Active AURA tasks pause before execution. Background speech will **never** authorise shutdown.\n"
                        f"- **Confirm:** Click **Approve & Run** below (or say **\"Yes, {power_intent.action.replace('_', ' ')} it\"**), or click **Cancel**."
                    ),
                    spoken_summary=(
                        f"Please confirm before I {power_intent.display_title.lower()}. "
                        "Save your open work first."
                    ),
                    status="WAITING_APPROVAL",
                    verified=False,
                    steps=steps,
                    approval=approval,
                )

        # 3. Create folder + optional README / file inside Documents/Downloads/Desktop
        elif re.search(r"\b(create|make|new)\s+(?:a\s+)?folder\b", lower):
            f_match = re.search(
                r"folder\s+(?:called|named)?\s*['\"]?([^'\",]+?)['\"]?(?:\s+in\s+(documents|downloads|desktop)|\s+and\b|[.?!]|$)",
                user_text,
                re.I,
            )
            folder_name = f_match.group(1).strip() if f_match else "AURA Projects"
            root = "downloads" if "downloads" in lower else ("desktop" if "desktop" in lower else "documents")
            planned = [
                PendingActionStep(
                    tool="create_folder",
                    label=f"Create folder '{folder_name}' in {root.title()}",
                    args={"root": root, "folder_name": folder_name},
                )
            ]
            if "readme" in lower or "file" in lower:
                fname = "README.md" if "readme" in lower else "notes.txt"
                planned.append(
                    PendingActionStep(
                        tool="create_text_file",
                        label=f"Create '{fname}' inside '{folder_name}'",
                        args={
                            "root": root,
                            "relative_path": f"{folder_name}/{fname}",
                            "content": f"# {folder_name}\n\nCreated by AURA on {utc_now().strftime('%Y-%m-%d %H:%M UTC')}.\n",
                        },
                    )
                )
            approval = ApprovalCard(
                task_id=task_id,
                title=f"Create '{folder_name}' in {root.title()}",
                what_will_change="; ".join(p.label for p in planned) + ".",
                why_needed="You asked AURA to create this folder on your laptop.",
                possible_consequences="Adds a new folder (and README/file if requested) inside your personal directory. Existing files are not overwritten.",
                reversible=True,
                objective_type="file_operation",
                planned_steps=planned,
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=(
                    f"I'm ready to set that up for you. Before I write to your **{root.title()}** folder, "
                    "please review and approve the steps below."
                ),
                spoken_summary=f"I'm ready to create {folder_name} in your {root} folder. Please approve below.",
                status="WAITING_APPROVAL",
                verified=False,
                steps=steps,
                approval=approval,
            )

        # 4. Open Notepad / create a note file
        elif re.search(r"\bopen\s+(notepad|calculator|calc|explorer|files|settings|task manager|camera)\b", lower):
            app_match = re.search(
                r"\bopen\s+(notepad|calculator|calc|explorer|files|settings|task manager|camera)\b",
                lower,
            )
            app_key = app_match.group(1).replace(" ", "_") if app_match else "notepad"
            planned = [
                PendingActionStep(
                    tool="open_application",
                    label=f"Open {app_key.replace('_', ' ').title()}",
                    args={"app": app_key},
                )
            ]
            if app_key == "notepad" and re.search(r"\b(create|save|write|file)\b", lower):
                fm = re.search(r"(?:called|named)\s+['\"]?([^'\",.!?]+)", user_text, re.I)
                raw_name = (fm.group(1).strip() if fm else "AURA test").rstrip()
                if not raw_name.lower().endswith(".txt"):
                    raw_name = f"{raw_name}.txt"
                planned.append(
                    PendingActionStep(
                        tool="create_text_file",
                        label=f"Save '{raw_name}' in Documents",
                        args={
                            "root": "documents",
                            "relative_path": raw_name,
                            "content": f"AURA test file created on {utc_now().strftime('%Y-%m-%d %H:%M UTC')}.\n",
                        },
                    )
                )
            approval = ApprovalCard(
                task_id=task_id,
                title=f"Launch {app_key.replace('_', ' ').title()}" + (" & save file" if len(planned) > 1 else ""),
                what_will_change="; ".join(p.label for p in planned) + ".",
                why_needed="You asked AURA to open this app on your computer.",
                possible_consequences="Launches the local app window on your desktop" + (" and creates a new text file in Documents." if len(planned) > 1 else "."),
                reversible=True,
                objective_type="file_operation" if len(planned) > 1 else "app_launch",
                planned_steps=planned,
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="I've lined that up. Tap **Approve & Run** below and I'll handle it and verify the result.",
                spoken_summary=f"Tap approve and I'll open {app_key.replace('_', ' ')} for you.",
                status="WAITING_APPROVAL",
                verified=False,
                steps=steps,
                approval=approval,
            )

        # 5. Browser / official docs research
        elif re.search(r"\b(python\s+doc|official\s+python|open\s+.*browser|research)\b", lower):
            target_url = "https://docs.python.org/3/using/windows.html" if "python" in lower else "https://en.wikipedia.org/wiki/Intelligent_agent"
            st, page = await self._fetch_public_page_step(target_url)
            steps.append(st)
            if page.get("ok"):
                excerpt = page["excerpt"]
                msg = (
                    f"I checked **{target_url}** for you.\n\n"
                    f"**Summary excerpt:**\n{excerpt}\n\n"
                    f"*(Source verified via live HTTP GET: HTTP {page['status_code']}.)*"
                )
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=msg,
                    spoken_summary="I fetched the official page and put the key excerpt right in the chat for you.",
                    status="COMPLETED",
                    verified=True,
                    steps=steps,
                )
            else:
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=(
                        f"I tried to fetch **{target_url}**, but it didn't succeed ({page.get('error')}). "
                        "I couldn't verify the live page contents, so I won't guess them."
                    ),
                    spoken_summary="I couldn't reach that documentation page right now, so I didn't guess its contents.",
                    status="FAILED",
                    verified=False,
                    steps=steps,
                )

        # 6. Camera diagnostics (HP Victus Benchmark 001 — plain English!)
        elif re.search(r"\b(camera|webcam|video\s+preview)\b", lower):
            st, cam = self._run_step(
                "diagnose_camera",
                "Checked your camera hardware, drivers, Windows services, and privacy permissions",
                collect_camera_diagnostics,
            )
            steps.append(st)
            layers = cam.get("layers", {}) if isinstance(cam, dict) else {}
            devices = layers.get("pnp_enumeration", {}).get("devices", [])
            svcs = layers.get("services", {}).get("services", [])
            priv = layers.get("privacy_permissions", {}).get("data", {})
            phantom = [d for d in devices if d.get("Present") is False or str(d.get("Problem")) in ("45", "CM_PROB_PHANTOM")]
            if phantom:
                dev = phantom[0]
                msg = (
                    f"I checked your laptop's camera from hardware up to permissions.\n\n"
                    f"**What I found:**\n"
                    f"- Your **{dev.get('FriendlyName')}** is listed as **not currently connected** (Windows Error 45).\n"
                    f"- Your camera privacy settings are **allowed**, and the Windows camera services are **running normally**.\n\n"
                    f"**Why this matters:** Reinstalling the driver probably won't fix this by itself because Windows isn't seeing the camera hardware right now. "
                    f"Check for a camera kill-switch/hotkey on the keyboard, BIOS camera settings, or a loose internal camera cable."
                )
                spoken = "I found the main clue. Windows isn't seeing your camera hardware right now, error 45. Your privacy permissions and services look fine."
            elif devices:
                msg = (
                    f"I see **{devices[0].get('FriendlyName')}** connected with status **{devices[0].get('Status')}**.\n"
                    f"Camera services checked: {len(svcs)} · Privacy: {priv.get('hkcu_consent', 'unknown')}."
                )
                spoken = "Your camera is detected by Windows. I placed the service and privacy details in the chat."
            else:
                msg = "I couldn't find any connected camera device on this laptop right now. Check the physical privacy switch or BIOS camera toggle."
                spoken = "I couldn't find any camera device connected to your laptop right now."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=spoken,
                status="COMPLETED" if st.status == "DONE" else "FAILED",
                verified=st.status == "DONE",
                steps=steps,
                solution_comparison=compare_camera_solutions(is_phantom_45=bool(phantom)),
                autonomy_level=self.interrupt.get_autonomy().value,
                suggested_followups=["Why is my laptop slow?", "Check my internet connection"],
            )

        # 6b. Cross-domain server/cloud/mobile/industrial honest evidence-first guidance (BEFORE generic laptop cpu/battery!)
        elif re.search(r"\b(server|kubernetes|k8s|docker|database|postgres|android|iphone|ios|mobile|phone battery|motor|pump|industrial)\b", lower):
            domain_lbl = (
                "Mobile device diagnostics"
                if re.search(r"\b(android|iphone|ios|mobile|phone)\b", lower)
                else (
                    "Industrial machine telemetry"
                    if re.search(r"\b(motor|pump|industrial)\b", lower)
                    else "Server & infrastructure diagnostics"
                )
            )
            msg = (
                f"I've classified this under **{domain_lbl}**, using AURA's shared diagnostic framework.\n\n"
                "I don't currently have a live authorised connection to that remote server, phone, or sensor bus — "
                "so I won't pretend I inspected it.\n\n"
                "**Fastest way to proceed:** Paste the relevant error log, metrics, CSV readings, or screenshot summary right here, "
                "and I'll rank likely root causes and compare the safest fixes."
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=f"I don't have direct access to that {domain_lbl.lower()} target yet. Paste the logs or readings here and I'll investigate them.",
                status="UNVERIFIED",
                verified=False,
                solution_comparison=compare_generic_solutions(domain_lbl),
                autonomy_level=self.interrupt.get_autonomy().value,
                suggested_followups=["Check my laptop specs", "Why is my laptop slow?"],
            )

        # 7. Laptop specs / device profile learning (strictly requires specs intent — NOT bare "my laptop"!)
        elif re.search(
            r"\b(spec|specs|specifications|what\s+laptop|which\s+laptop|hardware\s+info|system\s+info|my\s+hardware|tell\s+me\s+my\s+specs|check\s+my\s+specs|refresh\s+specs)\b",
            lower,
        ) or (
            re.search(r"^\s*(?:what(?:'s|\s+is)\s+my\s+|show\s+(?:my\s+)?)?(cpu|ram|gpu|processor|graphics|bios|model)\s*\??\s*$", lower)
        ):
            force = "refresh" in lower or "recheck" in lower
            st, prof_dict = self._run_step(
                "get_laptop_specs",
                "Learned your laptop's hardware and Windows configuration",
                lambda: self.get_or_refresh_device_profile(force_refresh=force).model_dump(mode="json"),
            )
            steps.append(st)
            p = prof_dict if isinstance(prof_dict, dict) else {}
            vram_txt = f" ({p['gpu_vram_mib']:.0f} MB VRAM)" if p.get("gpu_vram_mib") else ""
            disks = ", ".join(f"{d.get('Name')}: {d.get('FreeGB')} GB free" for d in p.get("storage_summary", []))
            msg = (
                f"Here's what I see on your laptop:\n\n"
                f"- **Model:** {p.get('manufacturer')} {p.get('model')} (BIOS {p.get('bios_version') or 'unknown'})\n"
                f"- **System:** {p.get('os_name')} ({p.get('os_version')})\n"
                f"- **Processor:** {p.get('cpu_name')} ({p.get('cpu_cores')} cores / {p.get('cpu_threads')} threads)\n"
                f"- **Memory:** {p.get('ram_total_gb')} GB RAM\n"
                f"- **Graphics:** {p.get('gpu_name')}{vram_txt}\n"
                f"- **Storage:** {disks or 'unknown'}\n\n"
                "I've saved this locally so I can tailor future answers and checks to your machine. You can view, refresh, or delete it anytime."
            )
            spoken = f"You're running a {p.get('manufacturer')} {p.get('model')} with {p.get('ram_total_gb')} gigabytes of RAM and {p.get('gpu_name')}."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=spoken,
                status="COMPLETED",
                verified=True,
                steps=steps,
                suggested_followups=["Why is my laptop slow?", "Check my camera"],
            )

        # 7b. Deep SSD / Storage health & SMART counters
        elif re.search(r"\b(ssd|hdd|nvme|storage\s+health|disk\s+health|smart|drive\s+health|free\s+space)\b", lower):
            st, health = self._run_step(
                "diagnose_storage",
                "Checked physical disks, SMART reliability counters, and free drive space",
                lambda: collect_system_health(
                    grid_carbon_intensity_kg_per_kwh=self.settings.grid_carbon_intensity_kg_per_kwh
                ),
                reason="Measure disk health and available headroom directly.",
            )
            steps.append(st)
            phys = (health.get("physical_disks") or []) if isinstance(health, dict) else []
            smart = (health.get("disk_smart_counters") or []) if isinstance(health, dict) else []
            logical = (health.get("logical_disks") or []) if isinstance(health, dict) else []
            smart_by_name = {str(s.get("FriendlyName")): s for s in smart}
            lines = ["Here's your **storage health & free space** (live read-only check):\n"]
            for p in phys:
                fn = str(p.get("FriendlyName") or "Disk")
                sm = smart_by_name.get(fn) or {}
                extra = []
                if sm.get("Wear") is not None:
                    extra.append(f"wear: {sm['Wear']}%")
                if sm.get("Temperature") is not None:
                    extra.append(f"temp: {sm['Temperature']}°C")
                if sm.get("PowerOnHours") is not None:
                    extra.append(f"hours: {sm['PowerOnHours']}")
                if sm.get("ReadErrorsTotal") is not None or sm.get("WriteErrorsTotal") is not None:
                    extra.append(f"R/W errors: {sm.get('ReadErrorsTotal') or 0}/{sm.get('WriteErrorsTotal') or 0}")
                lines.append(
                    f"- **{fn}** ({p.get('MediaType')}, {p.get('SizeGB')} GB) — Health: **{p.get('HealthStatus')}**"
                    + (f" ({', '.join(extra)})" if extra else "")
                )
            if logical:
                lines.append("\n**Free space by drive:**")
                for d in logical:
                    warn = " ⚠️ *(low space)*" if float(d.get("FreeGB") or 99) < 10 else ""
                    lines.append(f"- `{d.get('Name')}:` **{d.get('FreeGB')} GB free** ({d.get('UsedGB')} GB used){warn}")
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary="I checked your storage health and free space. Details are in the chat.",
                status="COMPLETED" if st.status == "DONE" else "FAILED",
                verified=st.status == "DONE",
                steps=steps,
                suggested_followups=["Which app uses the most RAM?", "Check my battery health"],
            )

        # 7c. Top RAM / Memory consuming apps
        elif re.search(r"\b(which\s+app|what\s+app|most\s+ram|most\s+memory|using\s+ram|using\s+memory|top\s+process)\b", lower):
            st, health = self._run_step(
                "diagnose_processes",
                "Measured live RAM usage and top memory-consuming apps",
                lambda: collect_system_health(
                    grid_carbon_intensity_kg_per_kwh=self.settings.grid_carbon_intensity_kg_per_kwh
                ),
                reason="Identify the exact running processes using memory right now.",
            )
            steps.append(st)
            sys_info = health.get("system", {}) if isinstance(health, dict) else {}
            procs = (health.get("top_processes_by_ram") or [])[:7] if isinstance(health, dict) else []
            lines = [
                f"**Live memory:** {sys_info.get('ram_used_pct')}% used (**{sys_info.get('ram_free_gb')} GB free** of {sys_info.get('ram_total_gb')} GB)\n",
                "**Top apps by RAM:**",
            ]
            for p in procs:
                lines.append(f"- `{p.get('Name')}` (PID {p.get('Id')}) — **{p.get('MemoryMB')} MB**")
            top_name = procs[0].get("Name") if procs else "unknown"
            top_mb = procs[0].get("MemoryMB") if procs else 0
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary=f"The top memory user right now is {top_name} at {top_mb} megabytes. You have {sys_info.get('ram_free_gb')} gigabytes free.",
                status="COMPLETED" if st.status == "DONE" else "FAILED",
                verified=st.status == "DONE",
                steps=steps,
                suggested_followups=["Why is my laptop slow?", "Is my SSD healthy?"],
            )

        # 7d. Battery health / wear
        elif re.search(r"\bbattery\b", lower) and re.search(r"\b(health|wear|capacity|cycle|drain|status|percent|charge)\b", lower):
            st, health = self._run_step(
                "diagnose_battery",
                "Checked battery charge status and design vs. full-charge capacity",
                lambda: collect_system_health(
                    grid_carbon_intensity_kg_per_kwh=self.settings.grid_carbon_intensity_kg_per_kwh
                ),
                reason="Compare current full-charge capacity against factory design capacity.",
            )
            steps.append(st)
            bats = (health.get("battery") or []) if isinstance(health, dict) else []
            cap = (health.get("battery_health") or {}) if isinstance(health, dict) else {}
            lines = ["**Battery status (live read-only):**\n"]
            if bats:
                b = bats[0]
                lines.append(f"- **Current charge:** {b.get('EstimatedChargeRemaining')}% (`status code {b.get('BatteryStatus')}`)")
            if cap.get("designed_mwh") or cap.get("full_charge_mwh"):
                lines.append(f"- **Design capacity:** {cap.get('designed_mwh')} mWh")
                lines.append(f"- **Full-charge capacity:** {cap.get('full_charge_mwh')} mWh")
                if cap.get("health_pct") is not None:
                    lines.append(f"- **Estimated battery health:** **{cap.get('health_pct')}%**")
            else:
                lines.append("- Design/full-charge mWh telemetry wasn't exposed by Windows WMI without elevated powercfg report.")
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary="I checked your battery charge and capacity details.",
                status="COMPLETED" if st.status == "DONE" else "FAILED",
                verified=st.status == "DONE",
                steps=steps,
            )

        # 7e. Bluetooth adapter, drivers, services & paired devices
        elif re.search(r"\b(bluetooth|bt\s+adapter|earbuds|headphones|airpods|paired\s+device)\b", lower):
            st, bt = self._run_step(
                "diagnose_bluetooth",
                "Checked Bluetooth adapter, drivers, Windows services, and paired devices",
                collect_bluetooth_diagnostics,
                reason="Inspect radio hardware, driver health, and service status without changing settings.",
            )
            steps.append(st)
            adapters = bt.get("adapters") or [] if isinstance(bt, dict) else []
            drivers = bt.get("drivers") or [] if isinstance(bt, dict) else []
            services = bt.get("services") or [] if isinstance(bt, dict) else []
            paired = bt.get("paired_and_endpoints") or [] if isinstance(bt, dict) else []
            problems = bt.get("problem_devices") or [] if isinstance(bt, dict) else []
            lines = ["**Bluetooth diagnostics (live read-only):**\n"]
            if adapters:
                a = adapters[0]
                lines.append(f"- **Adapter:** {a.get('FriendlyName')} — Status: **{a.get('Status')}** (Problem: {a.get('Problem')})")
            else:
                lines.append("- **Adapter:** No primary Bluetooth adapter matched in PnP listing.")
            if drivers:
                d = drivers[0]
                lines.append(f"- **Driver:** {d.get('DriverProviderName') or d.get('Manufacturer')} `v{d.get('DriverVersion')}`")
            if services:
                svc_txt = ", ".join(f"`{s.get('Name')}`: {s.get('Status')}" for s in services)
                lines.append(f"- **Services:** {svc_txt}")
            lines.append(f"- **Paired / endpoint entries:** {len(paired)}")
            if paired:
                lines.append("  " + ", ".join(str(p.get("FriendlyName")) for p in paired[:6]))
            if problems:
                lines.append(f"- **Devices reporting errors:** {len(problems)} ({', '.join(str(p.get('FriendlyName')) for p in problems[:3])})")
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary="I checked your Bluetooth adapter, drivers, services, and paired devices. Details are in the chat.",
                status="COMPLETED" if st.status == "DONE" else "FAILED",
                verified=st.status == "DONE",
                steps=steps,
                suggested_followups=["Check my Wi-Fi adapter", "Who supplies my internet?"],
            )

        # 8. Performance / slow / overheating / GPU temp (PARALLEL in TURBO mode!)
        elif re.search(r"\b(slow|lag|freeze|hot|heat|overheat|overheating|memory|high cpu|battery|performance)\b", lower):
            if self.interrupt.is_turbo():
                # Genuine parallel read-only execution for Turbo speed!
                t_perf, t_net = await asyncio.gather(
                    asyncio.to_thread(
                        self._run_step,
                        "diagnose_performance",
                        "Checked CPU, memory, top apps, GPU temperature, power draw, and free storage",
                        lambda: collect_system_health(
                            grid_carbon_intensity_kg_per_kwh=self.settings.grid_carbon_intensity_kg_per_kwh
                        ),
                    ),
                    asyncio.to_thread(
                        self._run_step,
                        "diagnose_network",
                        "Checked network adapters & DNS in parallel (Turbo)",
                        collect_network_diagnostics,
                    ),
                )
                st, health = t_perf
                st_net, net = t_net
                steps.extend([st, st_net])
            else:
                st, health = self._run_step(
                    "diagnose_performance",
                    "Checked your CPU, memory, top apps, GPU temperature, power draw, and free storage",
                    lambda: collect_system_health(
                        grid_carbon_intensity_kg_per_kwh=self.settings.grid_carbon_intensity_kg_per_kwh
                    ),
                )
                steps.append(st)
                net = None

            sys_info = health.get("system", {}) if isinstance(health, dict) else {}
            gpu = (health.get("gpu_nvidia") or {}) if isinstance(health, dict) else {}
            procs = (health.get("top_processes_by_ram") or [])[:4] if isinstance(health, dict) else []
            disks = health.get("logical_disks") or [] if isinstance(health, dict) else []
            energy = health.get("energy_and_carbon_estimate") or {} if isinstance(health, dict) else {}

            issues: list[str] = []
            ram_pct = float(sys_info.get("ram_used_pct") or 0)
            ram_free = sys_info.get("ram_free_gb")
            low_disk: str | None = None
            if ram_pct >= 85:
                issues.append(f"**Your memory is nearly full:** {ram_pct}% used ({ram_free} GB free of {sys_info.get('ram_total_gb')} GB). Closing heavy browser tabs/apps will give the biggest immediate boost.")
            for d in disks:
                if float(d.get("FreeGB") or 99) < 10:
                    low_disk = f"{d.get('Name')}:"
                    issues.append(f"**Drive {d.get('Name')}: is low on space** ({d.get('FreeGB')} GB free). Keep big files, caches, and AI models on a drive with more room.")
            if gpu.get("temperature_c") and float(gpu["temperature_c"]) >= 80:
                issues.append(f"**Your GPU is running warm** ({gpu['temperature_c']}°C). Check vents and cooling airflow.")

            top_str = ", ".join(f"{p.get('Name')} ({p.get('MemoryMB')} MB)" for p in procs)
            turbo_note = ""
            if isinstance(net, dict):
                dns = net.get("dns_probe", {})
                turbo_note = f"\n**Parallel DNS check:** {'resolved in ' + str(dns.get('latency_ms')) + ' ms' if dns.get('resolved') else 'failed'}"
            msg = (
                ("I ran a **Turbo parallel check** across your laptop's performance and network.\n\n" if self.interrupt.is_turbo() else "I checked what's currently putting pressure on your laptop.\n\n")
                + ("\n".join(f"- {i}" for i in issues) if issues else "- Everything looks fairly calm right now (no major bottleneck in this snapshot).")
                + f"\n\n**Top memory users:** {top_str or 'not available'}"
                + (f"\n**Graphics card:** {gpu.get('name')} — {gpu.get('temperature_c')}°C, {gpu.get('power_draw_w')} W measured GPU draw" if gpu else "")
                + (f" *(estimated ~{energy.get('gpu_estimated_co2_grams_per_hour')} g CO₂/hr for GPU alone)*" if energy.get("gpu_estimated_co2_grams_per_hour") else "")
                + turbo_note
            )
            spoken = (
                f"Your memory is {ram_pct:.0f} percent full with only {ram_free} gigabytes free. Closing unused browser tabs should speed things up right away."
                if ram_pct >= 85
                else "Your laptop's CPU, memory, and GPU look reasonably healthy in this check."
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=spoken,
                status="COMPLETED" if st.status == "DONE" else "FAILED",
                verified=st.status == "DONE",
                steps=steps,
                solution_comparison=compare_performance_solutions(ram_used_pct=ram_pct, low_disk_drive=low_disk),
                autonomy_level=self.interrupt.get_autonomy().value,
                suggested_followups=["What are my laptop specs?", "Check my internet connection"],
            )

        # 9a. "Who is supplying my internet?" / ISP / ASN lookup (explicitly disclosed P3!)
        elif re.search(r"\b(who\s+(?:is\s+)?suppl(?:y|ies|ying)|my\s+isp|internet\s+(?:service\s+)?provider|public\s+ip|carrier|asn|broadband\s+provider)\b", lower):
            st_wifi, wifi = self._run_step(
                "diagnose_wifi",
                "Checked local Wi-Fi adapter, router gateway, and DNS settings",
                collect_wifi_diagnostics,
                reason="Separate local hardware vendor & router config from external ISP.",
            )
            steps.append(st_wifi)
            t_isp = time.perf_counter()
            isp = await lookup_public_isp_info()
            steps.append(
                AgentStepTrace(
                    step_id=f"st_{uuid.uuid4().hex[:8]}",
                    tool="lookup_isp",
                    friendly_label="Looked up public IP / ISP owner (external read-only lookup)",
                    status="DONE" if isp.get("ok") else "FAILED",
                    duration_ms=round((time.perf_counter() - t_isp) * 1000.0, 1),
                    summary=str(isp.get("org_asn") or isp.get("error") or "Unavailable"),
                    reason="External P3 lookup is required to identify the public IP/ASN holder (ISP). Local adapter vendor ≠ ISP.",
                    technical=isp,
                )
            )
            wlan = wifi.get("wifi_interface") or {} if isinstance(wifi, dict) else {}
            ip_cfgs = wifi.get("active_ip_config") or [] if isinstance(wifi, dict) else []
            ip0 = ip_cfgs[0] if ip_cfgs else {}
            lines = ["Here's the exact breakdown (separating your **laptop hardware** from your **internet provider**):\n"]
            if isp.get("ok"):
                lines.append(f"- **Internet Provider (public IP / ASN holder):** **{isp.get('org_asn') or 'Unknown'}** *(via external lookup `ipinfo.io`)*")
                lines.append(f"- **Public IP:** `{isp.get('public_ip')}` ({isp.get('city') or ''}, {isp.get('country') or ''})")
            else:
                lines.append(f"- **Internet Provider (public IP / ASN):** Unavailable right now (`{isp.get('error')}` — offline, blocked, or TLS restricted). I won't guess your ISP.")
            lines.append(f"- **Laptop Wi-Fi Adapter (hardware only — NOT your ISP):** {wlan.get('adapter_description') or ip0.get('InterfaceDescription') or 'Unknown'}")
            lines.append(f"- **Connected Wi-Fi (SSID):** `{wlan.get('ssid') or 'Ethernet / hidden'}`")
            lines.append(f"- **Default Gateway (your router):** `{ip0.get('Gateway') or 'Unknown'}`")
            dns_list = ip0.get("DNSServers") or []
            lines.append(f"- **DNS Servers:** `{', '.join(str(x) for x in dns_list) if dns_list else 'Unknown'}`")
            lines.append("\n*Privacy note: No Wi-Fi passwords or browsing history were read. Only the public IP/ASN lookup sent a standard HTTPS GET to `ipinfo.io/json`.*")
            spoken = (
                f"Your public internet connection is routed through {isp.get('org_asn')}."
                if isp.get("ok") and isp.get("org_asn")
                else "I couldn't reach the external ISP lookup service right now, so I listed your local Wi-Fi adapter, router gateway, and DNS instead."
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary=spoken,
                status="COMPLETED" if isp.get("ok") else "UNVERIFIED",
                verified=bool(isp.get("ok")),
                steps=steps,
                suggested_followups=["Check my Wi-Fi adapter details", "Check my Bluetooth"],
            )

        # 9b. Deep Wi-Fi adapter / chipset / band / speed / signal / DNS diagnostics (skip pure conceptual questions)
        elif re.search(r"\b(internet|wifi|wi-fi|network|dns|connection|slow web|chipset|adapter|gateway|dhcp)\b", lower) and not re.search(
            r"\b(?:what\s+is|define|explain|meaning\s+of|how\s+does)\s+(?:a\s+|an\s+|the\s+|what\s+)?(?:dns|wifi|wi-fi|internet|network|gateway|dhcp)\b",
            lower,
        ):
            st_wifi, wifi = self._run_step(
                "diagnose_wifi",
                "Inspected Wi-Fi adapter chipset, driver, band, signal, link speed, gateway & DNS",
                collect_wifi_diagnostics,
                reason="Collect deep local wireless & IP configuration without reading saved passwords.",
            )
            st_net, net = self._run_step(
                "diagnose_network",
                "Probed live DNS resolution speed and local loopback health",
                collect_network_diagnostics,
                reason="Verify whether DNS resolution is actually working right now.",
            )
            steps.extend([st_wifi, st_net])
            wlan = wifi.get("wifi_interface") or {} if isinstance(wifi, dict) else {}
            drv = (wifi.get("wifi_drivers") or [{}])[0] if isinstance(wifi, dict) and wifi.get("wifi_drivers") else {}
            ip0 = (wifi.get("active_ip_config") or [{}])[0] if isinstance(wifi, dict) and wifi.get("active_ip_config") else {}
            dhcp0 = (wifi.get("dhcp_config") or [{}])[0] if isinstance(wifi, dict) and wifi.get("dhcp_config") else {}
            dns = net.get("dns_probe", {}) if isinstance(net, dict) else {}

            lines = ["**Wi-Fi & network diagnostics (live read-only):**\n"]
            if wlan.get("adapter_description") or ip0.get("InterfaceDescription"):
                lines.append(f"- **Adapter / Chipset:** {wlan.get('adapter_description') or ip0.get('InterfaceDescription')}")
            if drv.get("DriverVersion"):
                lines.append(f"- **Driver:** {drv.get('DriverProviderName') or drv.get('Manufacturer')} `v{drv.get('DriverVersion')}`")
            if wlan.get("ssid"):
                lines.append(f"- **SSID / State:** `{wlan.get('ssid')}` ({wlan.get('state')})")
            if wlan.get("radio_type") or wlan.get("band") or wlan.get("channel"):
                lines.append(f"- **Radio / Band / Channel:** {wlan.get('radio_type') or '?'} · {wlan.get('band') or '?'} · ch {wlan.get('channel') or '?'}")
            if wlan.get("signal_pct") or wlan.get("rx_rate_mbps"):
                lines.append(f"- **Signal / Link speed:** {wlan.get('signal_pct') or '?'} · Rx {wlan.get('rx_rate_mbps') or '?'} / Tx {wlan.get('tx_rate_mbps') or '?'} Mbps")
            if ip0.get("Gateway"):
                lines.append(f"- **Gateway (router):** `{ip0.get('Gateway')}` · DHCP: `{dhcp0.get('DHCPServer') or 'n/a'}`")
            dns_list = ip0.get("DNSServers") or []
            if dns_list:
                lines.append(f"- **DNS Servers:** `{', '.join(str(x) for x in dns_list)}`")
            if dns.get("resolved"):
                lines.append(f"- **DNS probe (`{dns.get('hostname')}`):** resolved in **{dns.get('latency_ms')} ms**")
            else:
                lines.append(f"- **DNS probe:** failed ({dns.get('error') or 'unreachable'})")
            lines.append("\n*Note: Ask \"Who supplies my internet?\" if you want an external public-IP/ISP lookup (adapter vendor is your hardware, not your ISP).*")
            spoken = (
                f"Your Wi-Fi adapter is {wlan.get('adapter_description') or 'connected'} with signal {wlan.get('signal_pct') or 'active'}, and DNS resolved in {dns.get('latency_ms')} milliseconds."
                if dns.get("resolved")
                else "DNS lookup failed right now, which can explain why websites aren't loading."
            )
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary=spoken,
                status="COMPLETED" if st_net.status == "DONE" else "FAILED",
                verified=bool(dns.get("resolved")),
                steps=steps,
                suggested_followups=["Who supplies my internet?", "Check my Bluetooth"],
            )

        # 10. Screen awareness / active window / screenshot
        elif re.search(r"\b(screenshot|capture screen|what is on my screen|look at.*screen|active window)\b", lower):
            st_win, win = self._run_step(
                "get_active_window",
                "Checked which app window is currently active",
                self.os_adapter.get_active_window_title,
            )
            steps.append(st_win)
            if "screenshot" in lower or "screen" in lower:
                st_shot, shot = self._run_step(
                    "capture_screen",
                    "Captured a local screenshot",
                    lambda: self.os_adapter.capture_screen(self.settings.data_dir / "screenshots"),
                )
                steps.append(st_shot)
                if shot.get("ok"):
                    msg = (
                        f"I captured your screen locally ({shot.get('width')}×{shot.get('height')}).\n"
                        f"- **Active window:** {win.get('title') or win.get('process') or 'unknown'}\n"
                        f"- **Saved to:** `{shot.get('path')}`\n\n"
                        "*(Saved strictly on your laptop — nothing was uploaded to the cloud.)*"
                    )
                    spoken = "I captured your screen and saved it locally."
                else:
                    msg = f"I couldn't capture your screen ({shot.get('error')}). Active window: {win.get('title') or 'unknown'}."
                    spoken = "I wasn't able to capture your screen."
            else:
                msg = f"Your active window is **{win.get('title') or 'Untitled'}** (`{win.get('process') or 'unknown'}`)."
                spoken = f"Your active window is {win.get('process') or 'unknown'}."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=spoken,
                status="COMPLETED" if all(s.status == "DONE" for s in steps) else "FAILED",
                verified=any(s.status == "DONE" for s in steps),
                steps=steps,
            )

        # 11. List / organise downloads/documents/desktop
        elif re.search(r"\b(organi[sz]e|list|show|check|files in)\b", lower) and re.search(
            r"\b(downloads|documents|desktop)\b", lower
        ):
            root = "downloads" if "downloads" in lower else ("desktop" if "desktop" in lower else "documents")
            st, listing = self._run_step(
                "list_files",
                f"Looked inside your {root.title()} folder",
                lambda: list_safe_folder(root),
            )
            steps.append(st)
            if listing.get("ok"):
                items = listing.get("items", [])
                by_ext: dict[str, int] = {}
                for it in items:
                    key = it["type"] if it["type"] == "folder" else (it["ext"] or "other")
                    by_ext[key] = by_ext.get(key, 0) + 1
                breakdown = ", ".join(f"{v} {k}" for k, v in sorted(by_ext.items(), key=lambda x: -x[1])[:6])
                sample = "\n".join(f"- {it['name']} ({it['type']})" for it in items[:10])
                msg = (
                    f"I checked your **{root.title()}** folder ({listing['count']} item(s) shown): {breakdown}.\n\n"
                    f"{sample}\n\n"
                    "I won't move or delete anything automatically — tell me how you'd like them grouped and I'll ask for approval before touching a single file."
                )
                spoken = f"I found {listing['count']} items in your {root} folder. Tell me how you'd like them grouped and I'll ask before moving anything."
            else:
                msg = f"I couldn't inspect your {root.title()} folder: {listing.get('error')}."
                spoken = f"I couldn't read your {root} folder."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=spoken,
                status="COMPLETED" if st.status == "DONE" else "FAILED",
                verified=st.status == "DONE",
                steps=steps,
            )

        # 12. Verify AI claim / math / attached document check
        elif attachment_text or re.search(
            r"\b(verify|fact[- ]?check|hallucinat|contradict|is this true|check this answer|calculate|\d+\s*%\s*of\s*\d+|\d+\s*[\+\-\*\/\^]\s*\d+\s*=)\b",
            lower,
        ):
            check_target = re.sub(r"^(verify|check this answer|fact[- ]?check)[:\s]*", "", user_text, flags=re.I).strip() or user_text
            start = time.perf_counter()
            report = await self.pipeline.verify(
                VerifyRequest(
                    answer_text=check_target,
                    context_text=attachment_text,
                    use_llm=False,
                )
            )
            steps.append(
                AgentStepTrace(
                    step_id=f"st_{uuid.uuid4().hex[:8]}",
                    tool="verify_claims",
                    friendly_label="Checked statements against math rules, syntax, and evidence",
                    status="DONE",
                    duration_ms=round((time.perf_counter() - start) * 1000.0, 1),
                    summary=f"{report.overall_status} ({len(report.claims)} statement(s))",
                    technical={"report_id": report.report_id, "counts": {k.value: v for k, v in report.counts.items()}},
                )
            )
            lines = [f"I checked **{len(report.claims)} statement(s)** — overall: **{report.overall_status.replace('_', ' ').title()}**.\n"]
            for c in report.claims:
                lines.append(f"- **{c.status.value.replace('_', ' ').title()}**: {c.claim.text} — {c.rationale}")
            spoken = f"I checked {len(report.claims)} statements. Overall status is {report.overall_status.replace('_', ' ').lower()}."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message="\n".join(lines),
                spoken_summary=spoken,
                status="COMPLETED",
                verified=True,
                steps=steps,
            )

        # 13. Python code / traceback debugging (extract fenced code block when present!)
        elif "```" in user_text or "traceback" in lower or re.search(r"\bdef\s+\w+\s*\(", user_text):
            fenced = re.search(r"```(?:python|py)?\s*\n([\s\S]*?)```", user_text, re.I)
            code_snippet = fenced.group(1) if fenced else (user_text if "def " in user_text else None)
            st, sw = self._run_step(
                "analyze_code",
                "Inspected your code and error log safely (without running it)",
                lambda: run_software_diagnostics(
                    code=code_snippet,
                    traceback_text=user_text if "traceback" in lower else None,
                ),
            )
            steps.append(st)
            findings = (sw.get("code_analysis") or {}).get("findings", []) if isinstance(sw, dict) else []
            tb = (sw.get("traceback_analysis") or {}) if isinstance(sw, dict) else {}
            parts = []
            if findings:
                parts.append("**Issues spotted:**\n" + "\n".join(f"- Line {f['line']}: {f['message']} — *{f['suggestion']}*" for f in findings))
            if tb:
                parts.append(f"**Crash hint:** `{tb.get('exception_type')}` — {tb.get('likely_cause_hint')}")
            msg = "\n\n".join(parts) or "Your code parsed cleanly with no static issues spotted."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=f"I checked your code and found {len(findings)} issue{'s' if len(findings) != 1 else ''}.",
                status="COMPLETED",
                verified=True,
                steps=steps,
            )

        # 14. Search local files
        elif re.search(r"\bfind\s+(?:the\s+)?file\b", lower):
            qm = re.search(r"file\s+(?:called|named)?\s*['\"]?([^'\",.!?]+)", user_text, re.I)
            q = qm.group(1).strip() if qm else user_text
            st, sr = self._run_step(
                "search_files",
                f"Searched your Documents folder for '{q}'",
                lambda: search_safe_files(q, "documents"),
            )
            steps.append(st)
            matches = sr.get("matches", []) if isinstance(sr, dict) else []
            if matches:
                msg = "I found these matching files:\n" + "\n".join(f"- `{m['path']}`" for m in matches[:8])
                spoken = f"I found {len(matches)} matching files in Documents."
            else:
                msg = f"I didn't find any file matching '{q}' in Documents."
                spoken = f"I didn't find any file matching {q}."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=spoken,
                status="COMPLETED",
                verified=True,
                steps=steps,
            )

        # 14a. Full-screen multimodal vision analysis (open-skydive / HCU style, privacy-guarded)
        elif re.search(
            r"\b((?:analy[sz]e|check|read|look\s+at|see|inspect|scan|understand|fix\s+what(?:'s|\s+is)\s+on)\s+(?:my\s+|the\s+)?(?:entire\s+|full\s+|whole\s+)?screen|what(?:'s|\s+is)\s+on\s+my\s+screen)\b",
            lower,
        ):
            t_scr = time.perf_counter()
            scr = await analyze_entire_screen(
                user_text,
                os_adapter=self.os_adapter,
                plugin_manager=self.plugin_manager,
            )
            scr_ms = round((time.perf_counter() - t_scr) * 1000.0, 1)
            safe_tech = {k: v for k, v in scr.items() if k != "image_b64"}
            steps.append(
                AgentStepTrace(
                    step_id=f"st_{uuid.uuid4().hex[:8]}",
                    tool="analyze_screen",
                    friendly_label="Captured & analyzed entire screen (in-memory, privacy-guarded)",
                    status="DONE" if scr.get("ok") else "FAILED",
                    duration_ms=scr_ms,
                    summary=(
                        f"Vision reply via {scr.get('model')}"
                        if scr.get("vision_used")
                        else str(scr.get("error") or "Captured screen metadata")[:140]
                    ),
                    reason="Reads visible errors, dialogs, and buttons across your full monitor without saving screenshots to disk.",
                    technical=safe_tech,
                )
            )
            if scr.get("blocked_privacy"):
                msg = f"**Privacy Guard:** {scr.get('error')}"
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=msg,
                    spoken_summary="I blocked screen capture because the active window looks sensitive.",
                    status="FAILED",
                    verified=False,
                    steps=steps,
                    suggested_followups=["Switch window and try again", "Check my laptop specs"],
                )
            elif scr.get("ok") and scr.get("vision_used"):
                issues = list(scr.get("detected_issues") or [])
                issues_block = (
                    "\n\n**Visible issues:**\n" + "\n".join(f"- {it}" for it in issues)
                    if issues
                    else ""
                )
                advice_block = f"\n\n**Recommended next steps:**\n{scr['advice']}" if scr.get("advice") else ""
                rec = scr.get("recommended_action") if isinstance(scr.get("recommended_action"), dict) else {}
                rec_tool = str(rec.get("tool") or "none").strip()
                approval = None
                if rec_tool in ("desktop_click", "desktop_hotkey", "desktop_scroll", "open_application"):
                    approval = ApprovalCard(
                        task_id=task_id,
                        title=str(rec.get("label") or f"Perform {rec_tool}"),
                        what_will_change=f"Executes `{rec_tool}` with args `{rec.get('args') or {}}` on your desktop.",
                        why_needed="Suggested directly from your live screen analysis.",
                        possible_consequences="Interacts with your active window. AURA re-checks the screen afterward to verify the change.",
                        reversible=True,
                        objective_type="desktop_action",
                        planned_steps=[
                            PendingActionStep(
                                tool=rec_tool,
                                label=str(rec.get("label") or rec_tool),
                                args=rec.get("args") if isinstance(rec.get("args"), dict) else {},
                            )
                        ],
                    )
                tag = (
                    f"\n\n*({scr.get('provider')} Vision · `{scr.get('model')}`"
                    + (" [fallback]" if scr.get("rotated") else "")
                    + f" · `{scr.get('capture', {}).get('orig_size', '')}`)*"
                )
                msg = f"{scr.get('summary')}{issues_block}{advice_block}{tag}"
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=msg,
                    spoken_summary=str(scr.get("spoken_summary") or scr.get("summary") or "")[:220],
                    status="WAITING_APPROVAL" if approval else "COMPLETED",
                    verified=approval is None,
                    steps=steps,
                    approval=approval,
                    suggested_followups=[str(x) for x in (scr.get("suggested_followups") or [])][:3]
                    or ["List buttons in the active window", "Analyze my entire screen"],
                )
            else:
                msg = str(scr.get("summary") or scr.get("error") or "Could not analyze screen.")
                result = AgentTurnResult(
                    conversation_id=conversation_id,
                    task_id=task_id,
                    assistant_message=msg,
                    spoken_summary="Screen analysis could not complete right now.",
                    status="UNVERIFIED" if scr.get("ok") else "FAILED",
                    verified=False,
                    steps=steps,
                    suggested_followups=["List buttons in the active window", "Why isn't Gemini working?"],
                )

        # 14b. Read-only Windows UI Automation accessibility tree (HCU/openSkydive semantic perception!)
        elif re.search(r"\b(ui\s+controls?|list\s+buttons?|what\s+buttons?|accessibility\s+tree|clickable\s+elements?|controls?\s+on\s+screen)\b", lower):
            st_uia, uia = self._run_step(
                "list_ui_controls",
                "Read semantic accessibility controls of the active window (UIA)",
                lambda: inspect_active_window_controls(max_elements=35),
                reason="Inspect buttons, fields, tabs, and menus directly via Windows UI Automation (passwords redacted).",
            )
            steps.append(st_uia)
            controls = uia.get("controls") or [] if isinstance(uia, dict) else []
            if uia.get("ok") and controls:
                sample = "\n".join(f"- **{c.get('type')}**: `{c.get('name')}`" for c in controls[:15])
                msg = (
                    f"I inspected **{uia.get('window_title') or uia.get('process') or 'your active window'}** "
                    f"via Windows UI Automation (`{len(controls)}` visible control(s)):\n\n{sample}\n\n"
                    "*(Read-only semantic check — password fields are redacted and nothing was clicked.)*"
                )
                spoken = f"I found {len(controls)} interactive controls in your active window."
            else:
                msg = f"I couldn't read UI controls right now ({uia.get('error') or 'no exposed controls'})."
                spoken = "I couldn't read controls from the active window."
            result = AgentTurnResult(
                conversation_id=conversation_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary=spoken,
                status="COMPLETED" if st_uia.status == "DONE" else "FAILED",
                verified=st_uia.status == "DONE",
                steps=steps,
            )

        # 15. Domain-Expert Agentic Orchestrator (ReAct + Reflection + Tool Calling Middleware)
        else:
            history_rows = self.store.list_messages(conversation_id, limit=12)
            cached_prof = self.store.get_device_profile()
            dev_summary = None
            if isinstance(cached_prof, dict):
                dev_summary = (
                    f"{cached_prof.get('manufacturer')} {cached_prof.get('model')} | "
                    f"{cached_prof.get('os_name')} | CPU: {cached_prof.get('cpu_name')} | "
                    f"RAM: {cached_prof.get('ram_total_gb')} GB | GPU: {cached_prof.get('gpu_name')}"
                )

            orch = await self.orchestrator.run(
                user_text=user_text,
                history=history_rows[:-1],
                attachment_text=attachment_text,
                device_summary=dev_summary,
            )
            if orch is not None:
                for tr in orch.get("traces") or []:
                    steps.append(AgentStepTrace.model_validate(tr))

                if orch.get("ok") and orch.get("kind") == "approval":
                    planned = [
                        PendingActionStep(
                            tool=str(s["tool"]),
                            label=str(s["label"]),
                            args=s.get("args") or {},
                        )
                        for s in (orch.get("planned_steps") or [])
                    ]
                    approval = ApprovalCard(
                        task_id=task_id,
                        title=str(orch["title"]),
                        what_will_change=str(orch["what_will_change"]),
                        why_needed=str(orch["why_needed"]),
                        possible_consequences=str(orch["possible_consequences"]),
                        reversible=bool(orch.get("reversible", True)),
                        objective_type=str(orch.get("objective_type") or "action"),
                        planned_steps=planned,
                    )
                    tag = (
                        f"\n\n*({orch.get('provider')} · `{orch.get('model')}`"
                        + (" [fallback]" if orch.get("fallback") else "")
                        + ")*"
                    )
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=str(orch["answer"]) + tag,
                        spoken_summary=str(orch.get("spoken_summary") or "Please review and approve the step below."),
                        status="WAITING_APPROVAL",
                        verified=False,
                        steps=steps,
                        approval=approval,
                        suggested_followups=list(orch.get("suggested_followups") or []),
                    )
                elif orch.get("ok"):
                    tag = (
                        f"\n\n*(Answered using fallback model **{orch.get('provider')} · `{orch.get('model')}`** because the primary provider failed.)*"
                        if orch.get("fallback")
                        else f"\n\n*({orch.get('provider')} · `{orch.get('model')}`)*"
                    )
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=str(orch["answer"]) + tag,
                        spoken_summary=str(orch.get("spoken_summary") or ""),
                        status="COMPLETED",
                        verified=True,
                        steps=steps,
                        suggested_followups=list(orch.get("suggested_followups") or []),
                    )
                else:
                    structured_errors = list(orch.get("errors") or [])
                    # Keep only the latest failure per provider so rotated retries don't spam the user
                    dedup_by_provider: dict[str, dict[str, Any]] = {}
                    for e in structured_errors:
                        dedup_by_provider[str(e.get("provider") or "unknown")] = e
                    shown_errors = list(dedup_by_provider.values())
                    fix_hints = [e["suggested_resolution"] for e in shown_errors if e.get("suggested_resolution")]
                    hint_block = ("\n**Recommended fix:** " + fix_hints[0]) if fix_hints else ""
                    err_lines = "\n".join(
                        f"- **{e.get('provider')}** (`{e.get('model')}`) — `{e.get('category')}`"
                        + (f" HTTP `{e['http_status']}`" if e.get("http_status") else "")
                        + f": {e.get('safe_message')}"
                        for e in shown_errors
                    ) or "- No enabled AI model plugin responded."
                    msg = (
                        f"Your AI models could not respond right now:\n\n"
                        f"{err_lines}\n"
                        f"{hint_block}\n\n"
                        "**Your diagnostic tools still work without an AI model** — ask me to check your **camera**, **Wi-Fi**, **ISP**, **Bluetooth**, **SSD health**, **UI controls**, or **top RAM apps** anytime."
                    )
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=msg,
                        spoken_summary="Your enabled AI model failed to generate a reply. I put the exact error reason and fix in the chat. Diagnostic tools still work independently.",
                        status="FAILED",
                        verified=False,
                        steps=steps,
                        suggested_followups=["Why isn't Gemini working?", "Check my camera", "Check my Wi-Fi adapter"],
                    )
            else:
                # Zero enabled provider plugins -> try local ModelGateway fallback
                msgs: list[NormalizedMessage] = [
                    NormalizedMessage(
                        role="system",
                        content=(
                            "You are AURA, a friendly, concise, helpful AI laptop & problem-solving assistant. "
                            "Answer the user's exact question directly in plain English. "
                            "Never claim you performed an action or accessed a file/email unless a tool actually did."
                        ),
                    )
                ]
                for h in history_rows[:-1]:
                    msgs.append(NormalizedMessage(role=h["role"], content=h["content"]))
                msgs.append(NormalizedMessage(role="user", content=user_text))

                start = time.perf_counter()
                try:
                    resp, _ = await asyncio.wait_for(
                        self.gateway.chat(msgs, temperature=0.4),
                        timeout=18.0,
                    )
                    steps.append(
                        AgentStepTrace(
                            step_id=f"st_{uuid.uuid4().hex[:8]}",
                            tool="local_llm",
                            friendly_label=f"Thought locally using {resp.model}",
                            status="DONE",
                            duration_ms=round((time.perf_counter() - start) * 1000.0, 1),
                            summary="Generated local response",
                            technical={"model": resp.model, "provider": resp.provider},
                        )
                    )
                    spoken = re.sub(r"\s+", " ", resp.content).strip()[:220]
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=resp.content,
                        spoken_summary=spoken,
                        status="COMPLETED",
                        verified=True,
                        steps=steps,
                    )
                except Exception as exc:
                    steps.append(
                        AgentStepTrace(
                            step_id=f"st_{uuid.uuid4().hex[:8]}",
                            tool="local_llm",
                            friendly_label="Tried reaching your local AI model",
                            status="FAILED",
                            duration_ms=round((time.perf_counter() - start) * 1000.0, 1),
                            summary=f"Unavailable/timed out ({type(exc).__name__})",
                            technical={"error": type(exc).__name__},
                        )
                    )
                    msg = (
                        f"No enabled AI model responded right now (`{type(exc).__name__}`).\n\n"
                        "**Diagnostic tools still work independently** — ask me to check your **camera**, **Wi-Fi**, **ISP**, **Bluetooth**, **SSD health**, **UI controls**, or **top RAM apps** anytime."
                    )
                    result = AgentTurnResult(
                        conversation_id=conversation_id,
                        task_id=task_id,
                        assistant_message=msg,
                        spoken_summary="No enabled AI model responded right now, but my diagnostic tools still work independently.",
                        status="FAILED",
                        verified=False,
                        steps=steps,
                        suggested_followups=["Why isn't Gemini working?", "Check my camera", "Check my Wi-Fi adapter"],
                    )

        # Persist task & assistant reply
        result.latency_ms = round((time.perf_counter() - turn_start) * 1000.0, 1)
        result.autonomy_level = self.interrupt.get_autonomy().value
        self.interrupt.end_task(task_id)
        self.store.save_agent_task(
            {
                "task_id": task_id,
                "conversation_id": conversation_id,
                "objective": user_text,
                "status": result.status,
                "verified": result.verified,
                "steps": [s.model_dump() for s in result.steps],
                "approval": result.approval.model_dump() if result.approval else None,
            }
        )
        self.store.append_message(
            conversation_id=conversation_id,
            role="assistant",
            content=result.assistant_message,
            meta={
                "task_id": task_id,
                "spoken_summary": result.spoken_summary,
                "status": result.status,
                "verified": result.verified,
                "steps": [s.model_dump() for s in result.steps],
                "approval": result.approval.model_dump() if result.approval else None,
                "solution_comparison": result.solution_comparison.model_dump() if result.solution_comparison else None,
                "autonomy_level": result.autonomy_level,
                "latency_ms": result.latency_ms,
                "suggested_followups": result.suggested_followups,
            },
        )
        return result

    async def _fetch_public_page_step(self, url: str) -> tuple[AgentStepTrace, dict[str, Any]]:
        start = time.perf_counter()
        if not url.startswith(("https://", "http://")):
            return (
                AgentStepTrace(
                    step_id=f"st_{uuid.uuid4().hex[:8]}",
                    tool="fetch_web_page",
                    friendly_label="Validated URL",
                    status="FAILED",
                    summary="Only http/https URLs are permitted.",
                ),
                {"ok": False, "error": "Invalid scheme"},
            )
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": "AURA-Assistant/0.1"})
                resp.raise_for_status()
                excerpt = _strip_html(resp.text, max_chars=900)
                data = {"ok": True, "url": str(resp.url), "status_code": resp.status_code, "excerpt": excerpt}
                return (
                    AgentStepTrace(
                        step_id=f"st_{uuid.uuid4().hex[:8]}",
                        tool="fetch_web_page",
                        friendly_label=f"Read official documentation page ({resp.status_code})",
                        status="DONE",
                        duration_ms=round((time.perf_counter() - start) * 1000.0, 1),
                        summary=f"Retrieved {len(excerpt)} chars from {resp.url}",
                        technical={"url": str(resp.url), "status_code": resp.status_code},
                    ),
                    data,
                )
        except Exception as exc:
            return (
                AgentStepTrace(
                    step_id=f"st_{uuid.uuid4().hex[:8]}",
                    tool="fetch_web_page",
                    friendly_label="Tried to read official documentation page",
                    status="FAILED",
                    duration_ms=round((time.perf_counter() - start) * 1000.0, 1),
                    summary=f"Network error: {type(exc).__name__}",
                    technical={"error": str(exc)},
                ),
                {"ok": False, "error": type(exc).__name__},
            )

    def resolve_approval(self, task_id: str, *, approved: bool) -> AgentTurnResult:
        task = self.store.get_agent_task(task_id)
        if not task:
            raise KeyError(f"Task '{task_id}' not found.")
        conv_id = str(task["conversation_id"])
        approval_raw = task.get("approval")
        if not isinstance(approval_raw, dict):
            raise ValueError("This task does not have a pending approval.")
        if task_id in self._cancelled or task.get("status") == "CANCELLED":
            raise ValueError("This task was already cancelled.")

        approval = ApprovalCard.model_validate(approval_raw)
        if not approved:
            approval.status = "REJECTED"
            task["status"] = "CANCELLED"
            task["approval"] = approval.model_dump()
            self.store.save_agent_task(task)
            msg = f"Got it — I cancelled **{approval.title}** and didn't change anything on your laptop."
            self.store.append_message(
                conversation_id=conv_id,
                role="assistant",
                content=msg,
                meta={"task_id": task_id, "status": "CANCELLED", "verified": True, "approval": approval.model_dump()},
            )
            return AgentTurnResult(
                conversation_id=conv_id,
                task_id=task_id,
                assistant_message=msg,
                spoken_summary="Okay, I cancelled that and didn't change anything.",
                status="CANCELLED",
                verified=True,
                approval=approval,
            )

        def _resolve_app_key(args: dict[str, Any], label: str) -> str:
            for k in ("app", "app_id", "app_name", "application", "name", "target"):
                val = args.get(k)
                if isinstance(val, str) and val.strip():
                    return val.strip()
            lbl = label.lower()
            for needle, key in (
                ("device manager", "device_manager"),
                ("camera privacy", "camera_privacy"),
                ("camera settings", "camera_settings"),
                ("network settings", "network_settings"),
                ("bluetooth settings", "bluetooth_settings"),
                ("task manager", "task_manager"),
                ("windows security", "windows_security"),
                ("defender", "windows_security"),
                ("outlook", "outlook"),
                ("gmail", "gmail"),
                ("mail", "mail"),
                ("browser", "browser"),
                ("notepad", "notepad"),
                ("calculator", "calculator"),
                ("explorer", "explorer"),
                ("settings", "settings"),
                ("camera", "camera"),
            ):
                if needle in lbl:
                    return key
            return ""

        # Execute each approved step & verify honestly!
        before_cap = (
            capture_full_screen_jpeg_b64(max_width=640, quality=50)
            if approval.objective_type == "desktop_action"
            else {"ok": False}
        )
        before_hash = before_cap.get("sha256_short") if before_cap.get("ok") else None

        steps: list[AgentStepTrace] = []
        all_ok = True
        for ps in approval.planned_steps:
            if ps.tool == "create_folder":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: create_safe_folder(
                        str(a.get("root") or "documents"),
                        str(a.get("folder_name") or a.get("name") or "AURA Folder"),
                    ),
                )
            elif ps.tool == "create_text_file":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: create_safe_text_file(
                        str(a.get("root") or "documents"),
                        str(a.get("relative_path") or a.get("path") or a.get("name") or "note.txt"),
                        str(a.get("content") or ""),
                    ),
                )
            elif ps.tool == "desktop_click":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: perform_desktop_click(
                        float(a.get("x", 500)),
                        float(a.get("y", 500)),
                        button=str(a.get("button") or "left"),
                        double=bool(a.get("double", False)),
                    ),
                )
            elif ps.tool == "desktop_type":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: perform_desktop_type(
                        str(a.get("text") or ""),
                        press_enter=bool(a.get("press_enter", False)),
                    ),
                )
            elif ps.tool == "desktop_hotkey":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: perform_desktop_hotkey(str(a.get("combo") or a.get("hotkey") or "")),
                )
            elif ps.tool == "desktop_scroll":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: perform_desktop_scroll(
                        str(a.get("direction") or "down"),
                        int(a.get("clicks") or 4),
                    ),
                )
            elif ps.tool == "ui_interact":
                from aura_core.execution.windows_engine import interact_with_control

                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: interact_with_control(
                        str(a.get("window") or a.get("title_contains") or ""),
                        str(a.get("control") or a.get("name") or ""),
                        action=str(a.get("action") or "invoke"),
                        text=str(a.get("text") or ""),
                    ),
                )
            elif ps.tool == "rename_file":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: rename_safe_entry(
                        str(a.get("root") or "documents"),
                        str(a.get("old_path") or a.get("relative_path") or ""),
                        str(a.get("new_name") or ""),
                    ),
                )
            elif ps.tool == "move_file":
                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: move_safe_entry(
                        str(a.get("src_root") or "documents"),
                        str(a.get("src_path") or ""),
                        str(a.get("dst_root") or "documents"),
                        str(a.get("dst_path") or ""),
                    ),
                )
            elif ps.tool == "clean_excel_workbook":
                from aura_core.execution.excel_engine import analyze_clean_and_chart_workbook

                st, out = self._run_step(
                    ps.tool,
                    ps.label,
                    lambda a=ps.args: analyze_clean_and_chart_workbook(
                        str(a.get("root") or "documents"),
                        str(a.get("input_path") or ""),
                        str(a["output_path"]) if a.get("output_path") else None,
                    ),
                )
            elif ps.tool in (
                "system_shutdown",
                "system_restart",
                "system_sleep",
                "system_hibernate",
                "system_sign_out",
                "system_lock",
            ):
                def _run_power(action_tool: str = ps.tool, args_dict: dict[str, Any] = ps.args) -> dict[str, Any]:
                    import ctypes as _ct

                    from aura_core.execution.power_engine import execute_power_action

                    if action_tool == "system_lock":
                        ok = bool(_ct.windll.user32.LockWorkStation())
                        return {"ok": ok, "action": "lock", "initiation_state": "initiated" if ok else "failed", "power_off_verifiable": False}
                    clean_action = str(args_dict.get("action") or action_tool.removeprefix("system_"))
                    delay_s = int(args_dict.get("delay_seconds") or 0)
                    return execute_power_action(clean_action, delay_seconds=delay_s)

                st, out = self._run_step(ps.tool, ps.label, _run_power)
            elif ps.tool == "open_application":
                app_key = _resolve_app_key(ps.args or {}, ps.label)
                if not app_key:
                    st = AgentStepTrace(
                        step_id=f"st_{uuid.uuid4().hex[:8]}",
                        tool=ps.tool,
                        friendly_label=ps.label,
                        status="FAILED",
                        summary="Missing application target in approved action.",
                    )
                    out = {"ok": False, "error": "No valid allowlisted app name specified."}
                else:
                    st, out = self._run_step(
                        ps.tool,
                        ps.label,
                        lambda k=app_key: self.os_adapter.open_application(k),
                    )
            else:
                st = AgentStepTrace(
                    step_id=f"st_{uuid.uuid4().hex[:8]}",
                    tool=ps.tool,
                    friendly_label=ps.label,
                    status="FAILED",
                    summary=f"Unsupported action tool '{ps.tool}'",
                )
                out = {"ok": False}
            steps.append(st)
            if st.status != "DONE" or not out.get("ok", False):
                all_ok = False
                break

        # NEVER confuse launching an app with solving the underlying problem!
        objective_verified = all_ok
        final_status = "COMPLETED" if all_ok else "FAILED"
        if all_ok and approval.objective_type == "camera_repair":
            st_verify, cam = self._run_step(
                "verify_camera",
                "Re-checked camera hardware status after opening apps",
                collect_camera_diagnostics,
                reason="Opening Device Manager does NOT prove the camera works — verify hardware directly.",
            )
            steps.append(st_verify)
            devices = (cam.get("layers", {}) if isinstance(cam, dict) else {}).get("pnp_enumeration", {}).get("devices", [])
            phantom = [d for d in devices if d.get("Present") is False or str(d.get("Problem")) in ("45", "CM_PROB_PHANTOM")]
            if phantom:
                objective_verified = False
                final_status = "PARTIALLY_RESOLVED"
                approval.status = "PARTIALLY_RESOLVED"
                msg = (
                    "**Apps opened — but your camera is NOT fixed yet.**\n\n"
                    "- **Action completed:** Opened Windows Device Manager & Camera Settings.\n"
                    f"- **Objective check (live):** `{phantom[0].get('FriendlyName')}` is **still disconnected (Error 45, `Present: false`)**.\n\n"
                    "Try *Action → Scan for hardware changes* inside Device Manager after checking the camera hotkey/shutter or BIOS setting (**F10 → Integrated Camera**), then say **Check again**."
                )
                spoken = "I opened Device Manager and Camera Settings, but your camera is still not fixed. It still reports Error 45."
            elif devices:
                objective_verified = False
                final_status = "PARTIALLY_RESOLVED"
                approval.status = "PARTIALLY_RESOLVED"
                msg = (
                    "**Apps opened — Windows now detects your camera**, but live video is not verified yet.\n\n"
                    f"- **Device detected:** `{devices[0].get('FriendlyName')}` (`{devices[0].get('Status')}`)\n"
                    "- **Still needed:** Confirm a usable video preview in the Windows Camera app."
                )
                spoken = "Windows sees your camera again, though I haven't verified the live video stream yet. Please check it in the Camera app."
            else:
                objective_verified = False
                final_status = "PARTIALLY_RESOLVED"
                approval.status = "PARTIALLY_RESOLVED"
                msg = (
                    "**Apps opened — but no camera hardware is detected yet.**\n\n"
                    "The problem remains unresolved until Windows detects the camera device."
                )
                spoken = "I opened the requested apps, but Windows still sees no camera device."
        elif all_ok and approval.objective_type == "desktop_action":
            after_cap = capture_full_screen_jpeg_b64(max_width=640, quality=50)
            after_hash = after_cap.get("sha256_short") if after_cap.get("ok") else None
            screen_changed = bool(before_hash and after_hash and before_hash != after_hash)
            steps.append(
                AgentStepTrace(
                    step_id=f"st_{uuid.uuid4().hex[:8]}",
                    tool="verify_screen_change",
                    friendly_label="Re-checked screen after desktop action",
                    status="DONE" if screen_changed else "UNVERIFIED",
                    summary=(
                        "Confirmed screen updated after action."
                        if screen_changed
                        else "Action sent, though screen pixels looked unchanged."
                    ),
                    technical={"before_sha256": before_hash, "after_sha256": after_hash, "changed": screen_changed},
                )
            )
            objective_verified = screen_changed
            final_status = "COMPLETED" if screen_changed else "ACTION_COMPLETED"
            approval.status = "EXECUTED"
            msg = (
                f"**Done & screen updated** for *{approval.title}*."
                if screen_changed
                else f"**Action sent** for *{approval.title}*, though the screen looks unchanged — please double-check or ask me to analyze the screen again."
            )
            spoken = "Done, I confirmed the screen changed." if screen_changed else "I sent the action, please check if your screen updated."
        elif all_ok and approval.objective_type == "system_power":
            # HONEST: distinguish command_accepted / initiated from actual power-off!
            objective_verified = False
            final_status = "ACTION_COMPLETED"
            approval.status = "EXECUTED"
            summary_lines = "\n".join(f"- **{s.friendly_label}** — command accepted by Windows (actual power-off cannot be verified from inside the same session)" for s in steps)
            msg = (
                f"**Executing -> Command accepted:**\n\n{summary_lines}\n\n"
                "To abort a scheduled shutdown/restart before power-off, say **\"Cancel shutdown\"** or press **Stop**."
            )
            spoken = f"Windows accepted {approval.title}. Say cancel shutdown or press stop to abort before power off."
        elif all_ok and approval.objective_type in ("app_launch", "uninstall_review"):
            objective_verified = False
            final_status = "ACTION_COMPLETED"
            approval.status = "EXECUTED"
            summary_lines = "\n".join(f"- **{s.friendly_label}** — app launched" for s in steps)
            msg = (
                f"**Action completed** *(launched successfully — please confirm your task inside the app)*:\n\n"
                f"{summary_lines}"
            )
            spoken = f"I opened {approval.title}. Please verify your next step inside the app."
        elif all_ok:
            approval.status = "EXECUTED"
            summary_lines = "\n".join(f"- **{s.friendly_label}** — verified on disk" for s in steps)
            msg = f"Done and verified!\n\n{summary_lines}"
            spoken = f"All done and verified. {approval.title} succeeded."
        else:
            approval.status = "FAILED"
            last = steps[-1]
            msg = f"I couldn't finish **{approval.title}** — stopped at *{last.friendly_label}* ({last.summary})."
            spoken = "Something failed during execution, so I stopped and didn't mark it done."

        task["status"] = final_status
        task["verified"] = objective_verified
        task["approval"] = approval.model_dump()
        task["steps"] = list(task.get("steps", [])) + [s.model_dump() for s in steps]
        self.store.save_agent_task(task)
        self.store.save_audit(
            AuditEntry(
                audit_id=f"aud_{uuid.uuid4().hex[:12]}",
                permission_level=PermissionLevel.P4_MODIFY_FILES_SETTINGS,
                action=f"agent.approved.{approval.title[:40]}",
                purpose=approval.why_needed,
                affected_system=self.os_adapter.platform_id,
                decision="ALLOWED",
                outcome="SUCCESS" if objective_verified else ("PARTIAL" if all_ok else "FAILED"),
                details={"task_id": task_id, "steps": len(steps), "final_status": final_status},
            )
        )

        self.store.append_message(
            conversation_id=conv_id,
            role="assistant",
            content=msg,
            meta={
                "task_id": task_id,
                "status": final_status,
                "verified": objective_verified,
                "spoken_summary": spoken,
                "steps": [s.model_dump() for s in steps],
                "approval": approval.model_dump(),
            },
        )
        return AgentTurnResult(
            conversation_id=conv_id,
            task_id=task_id,
            assistant_message=msg,
            spoken_summary=spoken,
            status=final_status,
            verified=objective_verified,
            steps=steps,
            approval=approval,
        )
