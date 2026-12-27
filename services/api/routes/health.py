"""Health, model catalog, and privacy/audit endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request

from aura_core import __version__
from aura_core.schemas.permissions import PrivacySettings
from aura_core.schemas.reports import HealthResponse, ModelsResponse
from services.api.dependencies import AppContainer

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def get_health(request: Request) -> HealthResponse:
    c: AppContainer = request.app.state.container
    ollama_ok, ollama_count = await c.gateway.health()
    db_ok = c.store.ping()
    status = "ok" if (ollama_ok and db_ok) else "degraded"
    return HealthResponse(
        status=status,
        version=__version__,
        environment=c.settings.env,
        ollama_reachable=ollama_ok,
        ollama_models_count=ollama_count,
        default_local_model=c.settings.default_local_model,
        cloud_configured=c.settings.cloud_configured,
        cloud_allowed=c.settings.allow_cloud_models,
        database_ok=db_ok,
        documents_count=c.store.count_documents() if db_ok else 0,
        reports_count=c.store.count_reports() if db_ok else 0,
        capabilities={
            "chat": True,
            "claim_extraction": True,
            "deterministic_math_check": True,
            "deterministic_python_syntax_check": True,
            "document_ingestion_txt_md_pdf": True,
            "conversation_conflict_check": True,
            "mcp_stdio_server": True,
            "universal_taxonomy_32_domains": True,
            "windows_camera_readonly_diag": True,
            "windows_health_thermal_energy": True,
            "windows_network_readonly_diag": True,
            "software_static_and_traceback": True,
            "agent_trace_auditor": True,
            "prompt_injection_scanner": True,
            "machina_telemetry_csv_json": True,
            "reliability_seed_benchmark_40": True,
            "live_web_search": False,
            "auto_kernel_driver_install": False,
            "voice_and_screen_recording": False,
            "live_industrial_plc_control": False,
        },
    )


@router.get("/models", response_model=ModelsResponse)
async def get_models(request: Request) -> ModelsResponse:
    c: AppContainer = request.app.state.container
    ollama_ok, models = await c.gateway.list_models()
    return ModelsResponse(
        default_local_model=c.settings.default_local_model,
        ollama_reachable=ollama_ok,
        cloud_configured=c.settings.cloud_configured,
        cloud_allowed=c.settings.allow_cloud_models,
        models=models,
    )


@router.get("/privacy", response_model=PrivacySettings)
async def get_privacy(request: Request) -> PrivacySettings:
    c: AppContainer = request.app.state.container
    return PrivacySettings(
        local_only=not (c.settings.allow_cloud_models and c.settings.cloud_configured),
        allow_cloud_models=c.settings.allow_cloud_models,
        cloud_configured=c.settings.cloud_configured,
        require_cloud_consent=c.settings.require_cloud_consent,
        default_local_model=c.settings.default_local_model,
        cloud_model=c.settings.cloud_model if c.settings.cloud_configured else None,
        ollama_base_url=c.settings.ollama_base_url,
    )


@router.get("/audit")
async def get_audit(request: Request, limit: int = 50) -> dict[str, object]:
    c: AppContainer = request.app.state.container
    return {"entries": c.store.list_audit_logs(limit=limit)}
