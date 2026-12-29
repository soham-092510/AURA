"""Shared dependency container wired once for the FastAPI application."""

from __future__ import annotations

from dataclasses import dataclass

from aura_core.agent.head_agent import AuraHeadAgent
from aura_core.config import Settings
from aura_core.diagnostics.engine import DiagnosticEngine
from aura_core.memory.store import AuraStore
from aura_core.memory.task_checkpoints import PersistentTaskStore
from aura_core.models.gateway import ModelGateway
from aura_core.models.plugin_manager import ProviderPluginManager
from aura_core.reliability.pipeline import ReliabilityPipeline
from aura_core.security.credentials import CredentialStore
from aura_core.security.local_auth import LocalSessionAuth


@dataclass
class AppContainer:
    settings: Settings
    auth: LocalSessionAuth
    store: AuraStore
    checkpoints: PersistentTaskStore
    credentials: CredentialStore
    plugin_manager: ProviderPluginManager
    gateway: ModelGateway
    pipeline: ReliabilityPipeline
    diagnostics: DiagnosticEngine
    head_agent: AuraHeadAgent


def create_container(settings: Settings | None = None) -> AppContainer:
    cfg = settings or Settings()
    cfg.ensure_dirs()
    auth = LocalSessionAuth(
        cfg.session_token_path,
        enabled=cfg.require_api_auth,
        persist_file=cfg.env != "test",
    )
    store = AuraStore(cfg.db_path)
    checkpoints = PersistentTaskStore(cfg.db_path)
    credentials = CredentialStore(cfg.data_dir / "credentials.dpapi.json")
    plugin_manager = ProviderPluginManager(settings=cfg, store=store, credentials=credentials)
    gateway = ModelGateway(cfg, audit_sink=store.save_audit)
    pipeline = ReliabilityPipeline(store=store, gateway=gateway)
    diagnostics = DiagnosticEngine(store=store, settings=cfg)
    head_agent = AuraHeadAgent(
        settings=cfg,
        store=store,
        gateway=gateway,
        pipeline=pipeline,
        diagnostics=diagnostics,
        plugin_manager=plugin_manager,
    )
    return AppContainer(
        settings=cfg,
        auth=auth,
        store=store,
        checkpoints=checkpoints,
        credentials=credentials,
        plugin_manager=plugin_manager,
        gateway=gateway,
        pipeline=pipeline,
        diagnostics=diagnostics,
        head_agent=head_agent,
    )
