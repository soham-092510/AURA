"""Main FastAPI application factory for AURA v0.1."""

from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from aura_core import __version__
from aura_core.config import Settings
from aura_core.observability.logging import configure_logging
from aura_core.security.local_auth import TOKEN_HEADER
from services.api.dependencies import create_container
from services.api.routes import (
    agent,
    chat,
    documents,
    health,
    platform,
    providers,
    reliability,
    reports,
)

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings()
    configure_logging(cfg.log_level)
    container = create_container(cfg)

    app = FastAPI(
        title="AURA API",
        version=__version__,
        description=(
            "AURA — Autonomous Universal Reasoning & Action (v0.1). "
            "Evidence-grounded AI reliability verification, hybrid local-first model gateway, "
            "and document/context provenance engine."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.state.container = container

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", TOKEN_HEADER],
    )

    public_paths = {
        "/",
        "/api/v1/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/docs/oauth2-redirect",
    }

    @app.middleware("http")
    async def security_and_request_id_middleware(request: Request, call_next):
        req_id = f"req_{uuid.uuid4().hex[:10]}"
        request.state.request_id = req_id

        # Enforce per-launch ephemeral loopback token on every non-public API route
        path = request.url.path
        if request.method != "OPTIONS" and path.startswith("/api/") and path not in public_paths:
            presented = request.headers.get(TOKEN_HEADER)
            if not container.auth.verify(presented):
                return JSONResponse(
                    status_code=401,
                    content={
                        "error": "Unauthorized",
                        "detail": "Missing or invalid local AURA session token.",
                        "code": "AUTH_REQUIRED" if not presented else "AUTH_INVALID",
                        "request_id": req_id,
                    },
                    headers={"X-Request-ID": req_id},
                )

        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.exception_handler(Exception)
    async def safe_unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", None)
        logger.exception("Unhandled error [%s]: %s", req_id, type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "detail": "An unexpected internal error occurred. Details were logged without exposing sensitive data.",
                "code": "INTERNAL_ERROR",
                "request_id": req_id,
            },
        )

    prefix = "/api/v1"
    app.include_router(health.router, prefix=prefix)
    app.include_router(chat.router, prefix=prefix)
    app.include_router(reliability.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(platform.router, prefix=prefix)
    app.include_router(agent.router, prefix=prefix)
    app.include_router(providers.router, prefix=prefix)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {
            "name": "AURA",
            "version": __version__,
            "status": "running",
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return app


app = create_app()
