"""Unit tests for the end-to-end ReliabilityPipeline and MCP server."""

from __future__ import annotations

import pytest

from aura_core.config import Settings
from aura_core.memory.store import AuraStore
from aura_core.models.gateway import ModelGateway
from aura_core.reliability.pipeline import ReliabilityPipeline
from aura_core.schemas.claims import VerificationStatus
from aura_core.schemas.reports import ChatMessage, VerifyRequest
from services.mcp.server import AuraMCPServer
from tests.conftest import FakeLocalProvider


@pytest.mark.asyncio
async def test_pipeline_verifies_mixed_claims_without_inventing_evidence(
    tmp_settings: Settings,
) -> None:
    store = AuraStore(tmp_settings.db_path)
    gw = ModelGateway(tmp_settings, local_provider=FakeLocalProvider())
    pipeline = ReliabilityPipeline(store=store, gateway=gw)

    req = VerifyRequest(
        answer_text=(
            "Python was created by Guido van Rossum in 1991 and is always faster than C++. "
            "15% of 200 is 35. "
            "Mars has 17 active metro stations."
        ),
        context_text=(
            "Python was created by Guido van Rossum and first released in 1991. "
            "Python is often slower than C++ and is not always faster than C++."
        ),
        use_llm=False,
    )
    report = await pipeline.verify(req)
    assert report.overall_status == "ISSUES_FOUND"
    assert report.counts[VerificationStatus.CONTRADICTED] >= 2
    assert report.counts[VerificationStatus.INSUFFICIENT_EVIDENCE] >= 1
    assert "30" in report.revised_answer
    assert "Unverified" in report.revised_answer
    # Persisted to SQLite
    loaded = store.get_report(report.report_id)
    assert loaded is not None
    assert loaded.report_id == report.report_id


@pytest.mark.asyncio
async def test_pipeline_detects_conversation_context_conflict(tmp_settings: Settings) -> None:
    store = AuraStore(tmp_settings.db_path)
    gw = ModelGateway(tmp_settings, local_provider=FakeLocalProvider())
    pipeline = ReliabilityPipeline(store=store, gateway=gw)

    req = VerifyRequest(
        answer_text="The project budget is 90000 USD.",
        conversation_history=[
            ChatMessage(role="user", content="Remember that the project budget is 50000 USD.")
        ],
        use_llm=False,
    )
    report = await pipeline.verify(req)
    assert report.counts[VerificationStatus.CONTEXT_CONFLICT] == 1
    assert report.overall_status == "CONTEXT_CONFLICT_FOUND"


@pytest.mark.asyncio
async def test_mcp_server_initialize_and_tool_calls(tmp_settings: Settings) -> None:
    server = AuraMCPServer(tmp_settings)

    init = await server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init is not None
    assert init["result"]["serverInfo"]["name"] == "aura-companion"

    listed = await server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tool_names = [t["name"] for t in listed["result"]["tools"]]  # type: ignore[index]
    assert "verify_claims" in tool_names
    assert "verify_calculation" in tool_names

    calc = await server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "verify_calculation", "arguments": {"statement": "2 + 2 = 5"}},
        }
    )
    assert calc is not None
    assert "CONTRADICTED" in calc["result"]["content"][0]["text"]
