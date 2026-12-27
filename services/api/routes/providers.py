"""REST API routes for LLM provider plugins and secure API key management."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from services.api.dependencies import AppContainer

router = APIRouter(tags=["providers"])


class ConnectKeyRequest(BaseModel):
    api_key: str = Field(..., min_length=4, max_length=512)
    base_url: str | None = Field(default=None, max_length=300)
    selected_model: str | None = Field(default=None, max_length=160)
    enable: bool = False


class UpdateProviderRequest(BaseModel):
    enabled: bool | None = None
    selected_model: str | None = Field(default=None, max_length=160)
    role: str | None = Field(default=None, max_length=32)
    base_url: str | None = Field(default=None, max_length=300)


@router.get("/providers")
async def list_providers(request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    items = c.plugin_manager.list_providers()
    return {
        "storage_backend": c.credentials.backend_name,
        "providers": items,
    }


@router.post("/providers/{provider_id}/connect")
async def connect_provider_key(
    provider_id: str, payload: ConnectKeyRequest, request: Request
) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    try:
        state = c.plugin_manager.save_key(
            provider_id,
            payload.api_key,
            base_url=payload.base_url,
            selected_model=payload.selected_model,
            enable=payload.enable,
        )
        return {"connected": True, "provider": state}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/providers/{provider_id}")
async def update_provider(
    provider_id: str, payload: UpdateProviderRequest, request: Request
) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    try:
        state = c.plugin_manager.update_provider(
            provider_id,
            enabled=payload.enabled,
            selected_model=payload.selected_model,
            role=payload.role,
            base_url=payload.base_url,
        )
        return {"updated": True, "provider": state}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/providers/{provider_id}/test")
async def test_provider(provider_id: str, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    try:
        return await c.plugin_manager.test_provider(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/providers/{provider_id}/key")
async def delete_provider_key(provider_id: str, request: Request) -> dict[str, Any]:
    c: AppContainer = request.app.state.container
    try:
        state = c.plugin_manager.delete_key(provider_id)
        return {"deleted": True, "provider": state}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
