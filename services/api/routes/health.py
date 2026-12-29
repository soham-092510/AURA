"""Health, model catalog, and privacy/audit endpoints."""

from __future__ import annotations

import asyncio
import importlib.util
import shutil
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request

from aura_core import __version__
from aura_core.perception import list_capture_backends
from aura_core.schemas.permissions import PrivacySettings
from aura_core.schemas.reports import HealthResponse, ModelsResponse
from aura_core.security.storage_guard import check_storage_preflight, preferred_cache_root
from services.api.dependencies import AppContainer

router = APIRouter(tags=["system"])

_OLLAMA_HEALTH_CACHE: dict[str, tuple[float, bool, int]] = {}
_OLLAMA_CACHE_TTL_S = 5.0
_STATIC_ENGINES_CACHE: dict[str, Any] | None = None


async def _cached_ollama_health(c: AppContainer) -> tuple[bool, int]:
    key = c.settings.ollama_base_url
    now = time.monotonic()
    hit = _OLLAMA_HEALTH_CACHE.get(key)
    if hit is not None and (now - hit[0]) < _OLLAMA_CACHE_TTL_S:
        return hit[1], hit[2]
    ok, count = await c.gateway.health()
    _OLLAMA_HEALTH_CACHE[key] = (now, ok, count)
    return ok, count


def _get_static_engines() -> dict[str, Any]:
    global _STATIC_ENGINES_CACHE
    if _STATIC_ENGINES_CACHE is None:
        _STATIC_ENGINES_CACHE = {
            "pywinauto_available": importlib.util.find_spec("pywinauto") is not None,
            "openpyxl_available": importlib.util.find_spec("openpyxl") is not None,
            "websockets_available": importlib.util.find_spec("websockets") is not None,
            "edge_cdp_binary_found": _find_edge_binary() is not None,
            "gdi_bitblt_capture": "unverified_in_bg_shell",
            "capture_backends": list_capture_backends(),
        }
    return _STATIC_ENGINES_CACHE


@router.get("/health", response_model=HealthResponse)
async def get_health(request: Request) -> HealthResponse:
    c: AppContainer = request.app.state.container
    (ollama_ok, ollama_count), db_ok = await asyncio.gather(
        _cached_ollama_health(c),
        asyncio.to_thread(c.store.ping),
    )
    status = "ok" if (ollama_ok and db_ok) else "degraded"
    docs_count, reports_count = (
        await asyncio.gather(
            asyncio.to_thread(c.store.count_documents),
            asyncio.to_thread(c.store.count_reports),
        )
        if db_ok
        else (0, 0)
    )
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
        documents_count=docs_count,
        reports_count=reports_count,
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


def _find_edge_binary() -> str | None:
    hit = shutil.which("msedge") or shutil.which("msedge.exe")
    if hit:
        return hit
    for candidate in (
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ):
        if candidate.exists():
            return str(candidate)
    return None


@router.get("/system/health")
async def get_system_health(request: Request) -> dict[str, Any]:
    """Protected, honest system health report (DB, auth, disk, vault, providers, engines)."""
    c: AppContainer = request.app.state.container

    def _collect_disk_info() -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
        data_d = check_storage_preflight(c.settings.data_dir)
        d_root = Path("D:\\")
        c_root = Path("C:\\")
        return (
            data_d,
            check_storage_preflight(c_root) if c_root.exists() else None,
            check_storage_preflight(d_root) if d_root.exists() else None,
        )

    (
        db_ok,
        (ollama_ok, ollama_count),
        providers,
        (data_disk, c_disk, d_disk),
    ) = await asyncio.gather(
        asyncio.to_thread(c.store.ping),
        _cached_ollama_health(c),
        asyncio.to_thread(c.plugin_manager.list_providers),
        asyncio.to_thread(_collect_disk_info),
    )

    provider_status_counts: dict[str, int] = {}
    provider_summaries: list[dict[str, Any]] = []
    for p in providers:
        st = str(p.get("last_status") or "unknown")
        provider_status_counts[st] = provider_status_counts.get(st, 0) + 1
        provider_summaries.append(
            {
                "provider_id": p["provider_id"],
                "enabled": bool(p["enabled"]),
                "has_key": bool(p["has_key"]),
                "last_status": st,
                "selected_model": p["selected_model"],
                "is_local": bool(p["is_local"]),
            }
        )

    overall = "ok" if (db_ok and data_disk["ok"]) else "degraded"
    return {
        "status": overall,
        "version": __version__,
        "environment": c.settings.env,
        "auth": {
            "enabled": c.auth.enabled,
            "scheme": "ephemeral_loopback_header",
            "header": "X-AURA-Token",
            "token_file_exists": c.auth.token_path.exists(),
        },
        "database": {
            "ok": db_ok,
            "path": str(c.settings.db_path),
        },
        "vault": {
            "backend": c.credentials.backend_name,
            "vault_file_exists": c.credentials.vault_path.exists(),
        },
        "disk": {
            "data_dir": data_disk,
            "c_drive": c_disk,
            "d_drive": d_disk,
            "preferred_cache_root": str(preferred_cache_root()),
        },
        "ollama": {
            "reachable": ollama_ok,
            "models_count": ollama_count,
            "base_url": c.settings.ollama_base_url,
            "cache_ttl_s": _OLLAMA_CACHE_TTL_S,
        },
        "providers": {
            "counts": provider_status_counts,
            "items": provider_summaries,
        },
        "engines": _get_static_engines(),
    }
