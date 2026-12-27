"""Platform routes: Taxonomy, Diagnostics, Action Approval/Execution/Rollback, Security Scan, Telemetry, and Benchmarks."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from aura_core.diagnostics.schemas import DiagnosticSession
from aura_core.security.injection import InjectionScanResult, scan_prompt_injection
from aura_core.taxonomy.ontology import (
    PROBLEM_DOMAINS,
    ROOT_CAUSE_DESCRIPTIONS,
    ProblemClassificationResult,
    classify_problem,
)
from evaluation.run_benchmark import run_seed_benchmark
from services.api.dependencies import AppContainer

router = APIRouter(tags=["platform"])


class ClassifyRequest(BaseModel):
    complaint: str = Field(..., min_length=1, max_length=4000)


class StartDiagnosticRequest(BaseModel):
    workflow_type: str = Field(
        default="auto",
        description="auto | camera | performance | system | network | software | agent_trace | machina_telemetry",
    )
    complaint: str = Field(default="", max_length=4000)
    payload: dict[str, Any] = Field(default_factory=dict)


class ApproveActionRequest(BaseModel):
    action_id: str
    approved: bool = True


class ExecuteActionRequest(BaseModel):
    session_id: str
    dry_run: bool = True


class RollbackActionRequest(BaseModel):
    session_id: str


class InjectionScanRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=50000)


class MachinaRequest(BaseModel):
    machine_name: str = Field(default="Sample Machine", max_length=200)
    metric_name: str = Field(default="vibration", max_length=100)
    unit: str = Field(default="mm/s", max_length=32)
    values: list[float] = Field(..., min_length=1, max_length=2000)
    timestamps: list[str] | None = None
    warning_threshold: float | None = None


@router.get("/taxonomy")
async def get_taxonomy() -> dict[str, Any]:
    return {
        "domains_count": len(PROBLEM_DOMAINS),
        "domains": [d.model_dump() for d in PROBLEM_DOMAINS],
        "root_causes": [
            {"category": k.value, "description": v} for k, v in ROOT_CAUSE_DESCRIPTIONS.items()
        ],
    }


@router.post("/taxonomy/classify", response_model=ProblemClassificationResult)
async def api_classify_problem(payload: ClassifyRequest) -> ProblemClassificationResult:
    return classify_problem(payload.complaint)


@router.post("/diagnostics/start", response_model=DiagnosticSession)
async def start_diagnostic(payload: StartDiagnosticRequest, request: Request) -> DiagnosticSession:
    c: AppContainer = request.app.state.container
    try:
        return c.diagnostics.start(
            workflow_type=payload.workflow_type,
            complaint=payload.complaint,
            payload=payload.payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/diagnostics")
async def list_diagnostics(request: Request, limit: int = 50) -> list[dict[str, Any]]:
    c: AppContainer = request.app.state.container
    return c.store.list_diagnostics(limit=limit)


@router.get("/diagnostics/{session_id}", response_model=DiagnosticSession)
async def get_diagnostic(session_id: str, request: Request) -> DiagnosticSession:
    c: AppContainer = request.app.state.container
    session = c.store.get_diagnostic(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Diagnostic session '{session_id}' not found.")
    return session


@router.post("/diagnostics/{session_id}/approve", response_model=DiagnosticSession)
async def approve_diagnostic_action(
    session_id: str, payload: ApproveActionRequest, request: Request
) -> DiagnosticSession:
    c: AppContainer = request.app.state.container
    try:
        return c.diagnostics.approve_action(
            session_id, payload.action_id, approved=payload.approved
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/diagnostics/{session_id}/cancel", response_model=DiagnosticSession)
async def cancel_diagnostic(session_id: str, request: Request) -> DiagnosticSession:
    c: AppContainer = request.app.state.container
    try:
        return c.diagnostics.cancel(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/actions/{action_id}/execute", response_model=DiagnosticSession)
async def execute_action(
    action_id: str, payload: ExecuteActionRequest, request: Request
) -> DiagnosticSession:
    c: AppContainer = request.app.state.container
    try:
        return c.diagnostics.execute_action(
            payload.session_id, action_id, dry_run=payload.dry_run
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/actions/{action_id}/rollback", response_model=DiagnosticSession)
async def rollback_action(
    action_id: str, payload: RollbackActionRequest, request: Request
) -> DiagnosticSession:
    c: AppContainer = request.app.state.container
    try:
        return c.diagnostics.rollback_action(payload.session_id, action_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/history")
async def get_unified_history(request: Request, q: str = "", limit: int = 40) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    query = q.strip().lower()
    reports = [r.model_dump(mode="json") for r in c.store.list_reports(limit=limit)]
    diags = c.store.list_diagnostics(limit=limit)
    if query:
        reports = [r for r in reports if query in str(r.get("answer_preview", "")).lower() or query in str(r.get("report_id", "")).lower()]
        diags = [d for d in diags if query in str(d.get("complaint", "")).lower() or query in str(d.get("workflow_type", "")).lower() or query in str(d.get("domain", "")).lower()]
    return {"reports": reports, "diagnostics": diags}


@router.post("/security/scan-injection", response_model=InjectionScanResult)
async def api_scan_injection(payload: InjectionScanRequest) -> InjectionScanResult:
    return scan_prompt_injection(payload.text)


@router.post("/telemetry/machina", response_model=DiagnosticSession)
async def api_machina_telemetry(payload: MachinaRequest, request: Request) -> DiagnosticSession:
    c: AppContainer = request.app.state.container
    return c.diagnostics.start(
        workflow_type="machina_telemetry",
        complaint=f"Analyze {payload.metric_name} telemetry for {payload.machine_name}",
        payload=payload.model_dump(),
    )


@router.post("/benchmarks/run")
async def api_run_benchmark() -> dict[str, Any]:
    return run_seed_benchmark()
