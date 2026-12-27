"""AURA Companion MCP Server (JSON-RPC 2.0 over stdio).

Exposes AURA's shared ReliabilityPipeline directly to MCP-compatible hosts
(e.g., Claude Desktop, Cursor, or custom MCP clients).

IMPORTANT HONEST LIMITATION:
An MCP server cannot automatically intercept or modify responses inside an external LLM.
External hosts must explicitly invoke these tools with the text/context they choose to share.
"""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

from aura_core import __version__
from aura_core.config import Settings
from aura_core.device.windows.camera import collect_camera_diagnostics
from aura_core.device.windows.system_health import collect_system_health
from aura_core.diagnostics.agent_diag import AgentTraceStep, audit_agent_trace
from aura_core.memory.store import AuraStore
from aura_core.models.gateway import ModelGateway
from aura_core.reliability.deterministic_checks import check_math_claim, check_python_syntax_claim
from aura_core.reliability.pipeline import ReliabilityPipeline
from aura_core.safety.consequence_engine import assess_action_consequences
from aura_core.schemas.reports import ChatMessage, VerifyRequest
from aura_core.security.injection import scan_prompt_injection

TOOLS: list[dict[str, Any]] = [
    {
        "name": "verify_claims",
        "description": (
            "Extract atomic claims from an AI-generated answer and verify them against "
            "deterministic tools (math AST, Python syntax), supplied context, conversation history, "
            "and AURA's local uploaded document store. Never invents evidence."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "answer_text": {"type": "string", "description": "AI answer to verify."},
                "context_text": {"type": "string", "description": "Optional grounding document or passage."},
                "conversation_history": {
                    "type": "array",
                    "description": "Optional prior conversation messages [{role, content}].",
                    "items": {
                        "type": "object",
                        "properties": {
                            "role": {"type": "string", "enum": ["user", "assistant", "system"]},
                            "content": {"type": "string"},
                        },
                        "required": ["role", "content"],
                    },
                },
                "use_llm": {"type": "boolean", "default": False},
            },
            "required": ["answer_text"],
        },
    },
    {
        "name": "verify_calculation",
        "description": "Deterministically verify an arithmetic, percentage, or inequality statement using a safe AST evaluator (zero code execution).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "statement": {"type": "string", "description": "e.g. '15% of 200 is 35' or '2 + 2 = 4'"},
            },
            "required": ["statement"],
        },
    },
    {
        "name": "verify_python_syntax",
        "description": "Check syntax of a Python fenced code block via ast.parse() without executing any code.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code string to parse."},
            },
            "required": ["code"],
        },
    },
    {
        "name": "diagnose_windows_camera",
        "description": "Run read-only Windows Kernel-to-Application camera diagnostics (PnP, drivers, services, privacy, event logs).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "inspect_system_health",
        "description": "Inspect read-only CPU, RAM, disk, battery, GPU thermals, and estimated energy/carbon metrics.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "assess_tool_risk",
        "description": "Assess consequences, reversibility, side effects, and permission level before executing an action.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action_type": {"type": "string"},
                "title": {"type": "string"},
            },
            "required": ["action_type"],
        },
    },
    {
        "name": "scan_prompt_injection",
        "description": "Heuristic scan for direct/indirect prompt injection patterns in supplied text.",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "audit_agent_trace",
        "description": "Audit an agent tool-call trace for infinite loops, retry storms, false completion claims, and unapproved high-risk actions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "steps": {"type": "array", "items": {"type": "object"}},
                "claimed_completed": {"type": "boolean", "default": False},
            },
            "required": ["steps"],
        },
    },
]


class AuraMCPServer:
    def __init__(self, settings: Settings | None = None) -> None:
        cfg = settings or Settings()
        cfg.ensure_dirs()
        self.store = AuraStore(cfg.db_path)
        self.gateway = ModelGateway(cfg, audit_sink=self.store.save_audit)
        self.pipeline = ReliabilityPipeline(store=self.store, gateway=self.gateway)

    async def handle_request(self, request: dict[str, Any]) -> dict[str, Any] | None:
        method = request.get("method")
        req_id = request.get("id")
        params = request.get("params") or {}

        # Notifications have no id
        if method == "notifications/initialized" or req_id is None:
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "aura-companion", "version": __version__},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

        if method == "tools/call":
            tool_name = params.get("name")
            args = params.get("arguments") or {}
            try:
                output = await self._call_tool(str(tool_name), args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(output, indent=2, default=str)}],
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    async def _call_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "verify_claims":
            history = [
                ChatMessage(role=m["role"], content=m["content"])
                for m in args.get("conversation_history", [])
            ]
            req = VerifyRequest(
                answer_text=str(args["answer_text"]),
                context_text=args.get("context_text"),
                conversation_history=history,
                use_llm=bool(args.get("use_llm", False)),
            )
            report = await self.pipeline.verify(req)
            return report.model_dump(mode="json")

        if name == "verify_calculation":
            res = check_math_claim(str(args["statement"]))
            if res is None:
                return {
                    "status": "NOT_APPLICABLE",
                    "rationale": "No deterministic arithmetic, percentage, or inequality expression was matched.",
                }
            return {
                "status": res.status.value,
                "confidence": res.confidence,
                "rationale": res.rationale,
                "evidence": res.evidence.model_dump(mode="json"),
                "suggested_correction": res.suggested_correction,
            }

        if name == "verify_python_syntax":
            raw = str(args["code"])
            fenced = raw if "```" in raw else f"```python\n{raw}\n```"
            res = check_python_syntax_claim(fenced)
            if res is None:
                return {"status": "NOT_APPLICABLE", "rationale": "No Python code block detected."}
            return {
                "status": res.status.value,
                "confidence": res.confidence,
                "rationale": res.rationale,
                "evidence": res.evidence.model_dump(mode="json"),
                "suggested_correction": res.suggested_correction,
            }

        if name == "diagnose_windows_camera":
            return collect_camera_diagnostics()

        if name == "inspect_system_health":
            return collect_system_health()

        if name == "assess_tool_risk":
            action_type = str(args["action_type"])
            title = str(args.get("title") or action_type)
            return assess_action_consequences("mcp_check", action_type, title).model_dump(mode="json")

        if name == "scan_prompt_injection":
            return scan_prompt_injection(str(args["text"])).model_dump(mode="json")

        if name == "audit_agent_trace":
            steps = [AgentTraceStep.model_validate(s) for s in args.get("steps", [])]
            return audit_agent_trace(steps, claimed_completed=bool(args.get("claimed_completed", False)))

        raise ValueError(f"Unknown MCP tool: {name}")


async def _run_stdio() -> None:
    server = AuraMCPServer()
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = await server.handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


def main() -> None:
    asyncio.run(_run_stdio())


if __name__ == "__main__":
    main()
