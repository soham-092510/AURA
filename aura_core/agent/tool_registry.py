"""Typed Agent-Computer Interface (ACI) Tool Registry with P0-P5 security guardrails.

Design principles (Anthropic 'Building Effective AI Agents' & OpenAI Playbook):
- Clear, concise tool names, descriptions, and argument constraints.
- Read-only diagnostic tools (P2) run automatically with zero user disruption.
- Consequential actions (P4) NEVER execute directly from an LLM tool call —
  they are emitted strictly as a human-approved `ApprovalCard` proposal.
- No arbitrary shell execution, no Pictures/Videos/passwords, no directory traversal.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from aura_core.agent.safe_files import list_safe_folder, search_safe_files
from aura_core.device.windows.bluetooth import collect_bluetooth_diagnostics
from aura_core.device.windows.camera import collect_camera_diagnostics
from aura_core.device.windows.network import collect_network_diagnostics
from aura_core.device.windows.system_health import collect_system_health
from aura_core.device.windows.uia import inspect_active_window_controls
from aura_core.device.windows.wifi import collect_wifi_diagnostics, lookup_public_isp_info
from aura_core.diagnostics.software_diag import run_software_diagnostics
from aura_core.os_adapter.base import OSAdapter
from aura_core.os_adapter.windows import ALLOWLISTED_APPS
from aura_core.security.injection import scan_prompt_injection


@dataclass(frozen=True)
class ToolSpec:
    name: str
    permission: str  # P1 | P2 | P3 | P4
    friendly_label: str
    description: str
    args_schema: dict[str, str]
    is_async: bool = False


TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        name="get_device_profile",
        permission="P2",
        friendly_label="Checked laptop hardware and Windows specs",
        description="Returns manufacturer, model, BIOS, OS build, CPU, RAM, GPU, and storage summary.",
        args_schema={"force_refresh": "optional bool"},
    ),
    ToolSpec(
        name="diagnose_camera",
        permission="P2",
        friendly_label="Inspected camera hardware, drivers, services, and privacy",
        description="Live read-only Windows PnP camera check (detects Error 45, Present flag, drivers, camsvc/FrameServer, privacy consent, event logs).",
        args_schema={},
    ),
    ToolSpec(
        name="diagnose_system_health",
        permission="P2",
        friendly_label="Measured CPU, RAM, top processes, GPU, SMART disks, and battery",
        description="Live system health snapshot including RAM %, top 10 RAM processes, GPU temp/VRAM/power, disk SMART wear/errors, and battery capacity.",
        args_schema={},
    ),
    ToolSpec(
        name="diagnose_wifi",
        permission="P2",
        friendly_label="Inspected Wi-Fi adapter, driver, signal, band, gateway, and DNS",
        description="Deep read-only Wi-Fi check (never reads saved Wi-Fi passwords). Distinguishes hardware vendor from router/DNS.",
        args_schema={},
    ),
    ToolSpec(
        name="diagnose_network",
        permission="P2",
        friendly_label="Probed network adapters, DNS latency, and local Ollama",
        description="Checks active adapters, IPv4 DNS servers, DNS probe latency, and loopback reachability.",
        args_schema={},
    ),
    ToolSpec(
        name="lookup_public_isp",
        permission="P3",
        friendly_label="Looked up public IP / ISP owner (external read-only lookup)",
        description="External HTTPS GET to ipinfo.io/json. Use ONLY when the user asks who supplies their internet, ISP, ASN, or public IP.",
        args_schema={},
        is_async=True,
    ),
    ToolSpec(
        name="diagnose_bluetooth",
        permission="P2",
        friendly_label="Inspected Bluetooth adapter, drivers, services, and paired devices",
        description="Read-only check of Bluetooth hardware, Problem codes, bthserv/BTAGService, and paired endpoints.",
        args_schema={},
    ),
    ToolSpec(
        name="list_safe_folder",
        permission="P2",
        friendly_label="Listed items inside authorised user folder",
        description="Lists names, types, and sizes inside 'documents', 'downloads', or 'desktop' only.",
        args_schema={"root": "'documents' | 'downloads' | 'desktop'"},
    ),
    ToolSpec(
        name="search_safe_files",
        permission="P2",
        friendly_label="Searched authorised user folder by filename",
        description="Searches filenames inside 'documents', 'downloads', or 'desktop' only.",
        args_schema={"query": "string", "root": "'documents' | 'downloads' | 'desktop'"},
    ),
    ToolSpec(
        name="get_active_window",
        permission="P2",
        friendly_label="Checked foreground application window",
        description="Returns active window title and process name.",
        args_schema={},
    ),
    ToolSpec(
        name="list_ui_controls",
        permission="P2",
        friendly_label="Read active window accessibility controls (UIA)",
        description="Semantic Windows UI Automation snapshot (buttons, tabs, edits, menus — passwords redacted) of the active window.",
        args_schema={},
    ),
    ToolSpec(
        name="analyze_screen",
        permission="P2",
        friendly_label="Captured and visually analyzed entire primary screen",
        description="Full-screen visual capture (in-memory JPEG, privacy-guarded against password/banking windows) analyzed by Gemini Vision to see errors, dialogs, and clickable coordinates.",
        args_schema={"question": "optional string"},
        is_async=True,
    ),
    ToolSpec(
        name="analyze_python_code",
        permission="P1",
        friendly_label="Statically analysed Python code or traceback",
        description="Safely checks Python AST syntax/issues and exception tracebacks without executing code.",
        args_schema={"code": "optional string", "traceback_text": "optional string"},
    ),
    ToolSpec(
        name="scan_prompt_injection",
        permission="P1",
        friendly_label="Scanned text for prompt-injection patterns",
        description="Heuristic security scan for embedded override instructions in untrusted content.",
        args_schema={"text": "string"},
    ),
)

TOOL_MAP: dict[str, ToolSpec] = {t.name: t for t in TOOL_SPECS}


def render_tool_catalog_for_prompt() -> str:
    """Compact token-lean tool catalog for the orchestrator system prompt."""
    lines = []
    for t in TOOL_SPECS:
        args_txt = json.dumps(t.args_schema) if t.args_schema else "{}"
        lines.append(f"- {t.name} [{t.permission}] args={args_txt}: {t.description}")
    lines.append(
        f"\nAllowlisted apps for propose_approval (tool='open_application'): {', '.join(sorted(ALLOWLISTED_APPS))}"
    )
    lines.append("Allowlisted file roots for propose_approval (create_folder / create_text_file): documents, downloads, desktop")
    return "\n".join(lines)


def _compact_json(data: Any, max_chars: int = 3800) -> str:
    """Trim large tool payloads so the LLM stays fast and within low token budgets."""
    try:
        raw = json.dumps(data, default=str, ensure_ascii=False)
    except Exception:
        raw = str(data)
    if len(raw) <= max_chars:
        return raw
    return raw[:max_chars] + "... [truncated for speed]"


class AuraToolExecutor:
    """Executes only registered read-only ACI tools under strict allowlist enforcement."""

    def __init__(
        self,
        *,
        os_adapter: OSAdapter,
        get_device_profile: Callable[..., dict[str, Any]],
        grid_carbon_intensity: float = 0.475,
    ) -> None:
        self.os_adapter = os_adapter
        self._get_device_profile = get_device_profile
        self._grid_carbon = grid_carbon_intensity
        self._plugin_manager = None

    def get_spec(self, name: str) -> ToolSpec | None:
        return TOOL_MAP.get(name.strip())

    async def execute(self, name: str, args: dict[str, Any]) -> tuple[bool, dict[str, Any], str]:
        """Run a registered read-only tool. Returns (ok, raw_dict, compact_observation_text)."""
        spec = self.get_spec(name)
        if spec is None:
            err = {"ok": False, "error": f"Tool '{name}' is not in AURA's allowlisted registry."}
            return False, err, _compact_json(err)

        safe_args = args if isinstance(args, dict) else {}
        try:
            if spec.name == "get_device_profile":
                out = self._get_device_profile(force_refresh=bool(safe_args.get("force_refresh", False)))
            elif spec.name == "diagnose_camera":
                out = collect_camera_diagnostics()
            elif spec.name == "diagnose_system_health":
                out = collect_system_health(grid_carbon_intensity_kg_per_kwh=self._grid_carbon)
            elif spec.name == "diagnose_wifi":
                out = collect_wifi_diagnostics()
            elif spec.name == "diagnose_network":
                out = collect_network_diagnostics()
            elif spec.name == "lookup_public_isp":
                out = await lookup_public_isp_info()
            elif spec.name == "diagnose_bluetooth":
                out = collect_bluetooth_diagnostics()
            elif spec.name == "list_safe_folder":
                root = str(safe_args.get("root") or "documents").lower()
                out = list_safe_folder(root)
            elif spec.name == "search_safe_files":
                root = str(safe_args.get("root") or "documents").lower()
                q = str(safe_args.get("query") or "").strip()
                out = search_safe_files(q, root) if q else {"ok": False, "error": "Missing query."}
            elif spec.name == "get_active_window":
                out = self.os_adapter.get_active_window_title()
            elif spec.name == "list_ui_controls":
                out = inspect_active_window_controls(max_elements=35)
            elif spec.name == "analyze_screen":
                from aura_core.agent.screen_agent import analyze_entire_screen

                out = await analyze_entire_screen(
                    str(safe_args.get("question") or "Analyze my entire screen."),
                    os_adapter=self.os_adapter,
                    plugin_manager=self._plugin_manager,
                )
            elif spec.name == "analyze_python_code":
                out = run_software_diagnostics(
                    code=str(safe_args["code"]) if safe_args.get("code") else None,
                    traceback_text=str(safe_args["traceback_text"]) if safe_args.get("traceback_text") else None,
                )
            elif spec.name == "scan_prompt_injection":
                out = scan_prompt_injection(str(safe_args.get("text") or "")).model_dump()
            else:
                out = {"ok": False, "error": f"No executor bound for '{spec.name}'."}
        except Exception as exc:
            out = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

        ok = True
        if isinstance(out, dict) and out.get("ok") is False:
            ok = False
        return ok, out if isinstance(out, dict) else {"value": out}, _compact_json(out)
