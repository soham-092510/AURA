"""LLM provider plugin manager — connects local & cloud LLMs with DPAPI-protected keys.

Rules:
- Local Ollama is enabled by default and requires no API key.
- Cloud providers (OpenAI, Anthropic, Gemini, OpenRouter, custom OpenAI-compatible)
  are disabled by default until the user explicitly enters an API key AND enables them.
- Official key-generation URLs are included so the user can create keys directly on
  each provider's official website. AURA never supplies shared/third-party keys.
- Raw keys are NEVER returned to the API or stored in SQLite/logs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

from aura_core.config import Settings
from aura_core.memory.store import AuraStore
from aura_core.models.providers.anthropic import AnthropicProvider
from aura_core.models.providers.base import LLMProvider
from aura_core.models.providers.gemini import GeminiProvider
from aura_core.models.providers.ollama import OllamaProvider
from aura_core.models.providers.openai_compat import OpenAICompatibleProvider
from aura_core.security.credentials import CredentialStore


@dataclass(frozen=True)
class ProviderCatalogEntry:
    provider_id: str
    display_name: str
    vendor: str
    description: str
    is_local: bool
    requires_api_key: bool
    key_page_url: str
    docs_url: str
    default_base_url: str
    default_model: str
    suggested_models: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    supports_custom_base_url: bool = False


PROVIDER_CATALOG: tuple[ProviderCatalogEntry, ...] = (
    ProviderCatalogEntry(
        provider_id="ollama",
        display_name="Ollama (Local AI)",
        vendor="Ollama",
        description="Runs models privately on your laptop with zero cloud data sharing.",
        is_local=True,
        requires_api_key=False,
        key_page_url="https://ollama.com/download",
        docs_url="https://github.com/ollama/ollama",
        default_base_url="http://127.0.0.1:11434",
        default_model="qwen2.5-coder:3b",
        suggested_models=["qwen2.5-coder:3b", "llama3.2:3b", "qwen2.5:7b"],
        capabilities=["chat", "local_private", "code", "offline"],
        supports_custom_base_url=True,
    ),
    ProviderCatalogEntry(
        provider_id="openai",
        display_name="OpenAI (ChatGPT API)",
        vendor="OpenAI",
        description="Fast reasoning and general-purpose models via your personal OpenAI API key.",
        is_local=False,
        requires_api_key=True,
        key_page_url="https://platform.openai.com/api-keys",
        docs_url="https://platform.openai.com/docs",
        default_base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        suggested_models=["gpt-4o-mini", "gpt-4o", "o3-mini"],
        capabilities=["chat", "reasoning", "code", "json_mode"],
    ),
    ProviderCatalogEntry(
        provider_id="anthropic",
        display_name="Anthropic Claude",
        vendor="Anthropic",
        description="High-accuracy analysis, coding, and careful reasoning using your Claude API key.",
        is_local=False,
        requires_api_key=True,
        key_page_url="https://console.anthropic.com/settings/keys",
        docs_url="https://docs.anthropic.com",
        default_base_url="https://api.anthropic.com",
        default_model="claude-sonnet-4-20250514",
        suggested_models=[
            "claude-sonnet-4-20250514",
            "claude-3-5-sonnet-latest",
            "claude-3-5-haiku-latest",
        ],
        capabilities=["chat", "reasoning", "code"],
    ),
    ProviderCatalogEntry(
        provider_id="gemini",
        display_name="Google Gemini",
        vendor="Google",
        description="Fast multimodal and long-context models via Google AI Studio API key.",
        is_local=False,
        requires_api_key=True,
        key_page_url="https://aistudio.google.com/app/apikey",
        docs_url="https://ai.google.dev/gemini-api/docs",
        default_base_url="https://generativelanguage.googleapis.com/v1beta",
        default_model="gemini-2.0-flash",
        suggested_models=["gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-pro"],
        capabilities=["chat", "reasoning", "code", "json_mode"],
    ),
    ProviderCatalogEntry(
        provider_id="openrouter",
        display_name="OpenRouter",
        vendor="OpenRouter",
        description="One key to access dozens of models (OpenAI, Claude, Gemini, DeepSeek, Llama).",
        is_local=False,
        requires_api_key=True,
        key_page_url="https://openrouter.ai/keys",
        docs_url="https://openrouter.ai/docs",
        default_base_url="https://openrouter.ai/api/v1",
        default_model="openai/gpt-4o-mini",
        suggested_models=[
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-sonnet",
            "google/gemini-2.0-flash-001",
            "deepseek/deepseek-chat",
        ],
        capabilities=["chat", "reasoning", "code", "multi_vendor"],
    ),
    ProviderCatalogEntry(
        provider_id="openai-compatible",
        display_name="Custom OpenAI-Compatible",
        vendor="Custom",
        description="Connect any compatible endpoint (Groq, Together, DeepSeek, LM Studio, vLLM).",
        is_local=False,
        requires_api_key=False,
        key_page_url="https://console.groq.com/keys",
        docs_url="https://platform.openai.com/docs/api-reference/chat",
        default_base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.3-70b-versatile",
        suggested_models=["llama-3.3-70b-versatile", "deepseek-chat"],
        capabilities=["chat", "custom_endpoint"],
        supports_custom_base_url=True,
    ),
)

CATALOG_MAP: dict[str, ProviderCatalogEntry] = {p.provider_id: p for p in PROVIDER_CATALOG}
VALID_ROLES = ("general", "primary", "fast", "reasoning", "fallback")


class ProviderPluginManager:
    """Manages provider connection states, DPAPI-stored keys, testing, and routing."""

    def __init__(
        self,
        *,
        settings: Settings,
        store: AuraStore,
        credentials: CredentialStore,
    ) -> None:
        self.settings = settings
        self.store = store
        self.credentials = credentials

    def _env_key(self, provider_id: str) -> str:
        if provider_id == "openai":
            return self.settings.cloud_api_key if "openai.com" in self.settings.cloud_base_url else ""
        if provider_id == "anthropic":
            return self.settings.anthropic_api_key
        if provider_id == "gemini":
            return self.settings.gemini_api_key
        if provider_id == "openai-compatible":
            return self.settings.cloud_api_key
        return ""

    def _get_entry(self, provider_id: str) -> ProviderCatalogEntry:
        pid = provider_id.strip().lower()
        if pid not in CATALOG_MAP:
            raise KeyError(f"Unknown provider '{provider_id}'.")
        return CATALOG_MAP[pid]

    def _effective_state(self, entry: ProviderCatalogEntry) -> dict[str, Any]:
        row = self.store.get_provider_connection(entry.provider_id)
        env_key = self._env_key(entry.provider_id)
        key_status = self.credentials.status(entry.provider_id, env_fallback=env_key)

        default_base = (
            self.settings.ollama_base_url if entry.provider_id == "ollama" else entry.default_base_url
        )
        default_model = (
            self.settings.default_local_model
            if entry.provider_id == "ollama"
            else entry.default_model
        )

        enabled = bool(row["enabled"]) if row is not None else entry.is_local
        # Never allow a key-required cloud provider to stay effectively enabled without a key
        ready = (not entry.requires_api_key) or bool(key_status["has_key"])

        return {
            "provider_id": entry.provider_id,
            "display_name": entry.display_name,
            "vendor": entry.vendor,
            "description": entry.description,
            "is_local": entry.is_local,
            "requires_api_key": entry.requires_api_key,
            "key_page_url": entry.key_page_url,
            "docs_url": entry.docs_url,
            "supports_custom_base_url": entry.supports_custom_base_url,
            "base_url": (row["base_url"] if row and row.get("base_url") else default_base),
            "selected_model": (
                row["selected_model"] if row and row.get("selected_model") else default_model
            ),
            "suggested_models": list(entry.suggested_models),
            "capabilities": list(entry.capabilities),
            "role": (row["role"] if row and row.get("role") else ("primary" if entry.is_local else "general")),
            "enabled": enabled,
            "ready": ready,
            "has_key": bool(key_status["has_key"]),
            "key_mask": str(key_status["key_mask"]),
            "key_source": str(key_status["key_source"]),
            "storage_backend": str(key_status["storage_backend"]),
            "last_tested_at": row["last_tested_at"] if row else None,
            "last_status": row["last_status"] if row else "untested",
            "last_error": row["last_error"] if row else None,
        }

    def list_providers(self) -> list[dict[str, Any]]:
        return [self._effective_state(entry) for entry in PROVIDER_CATALOG]

    def get_provider_state(self, provider_id: str) -> dict[str, Any]:
        return self._effective_state(self._get_entry(provider_id))

    def save_key(
        self,
        provider_id: str,
        api_key: str,
        *,
        base_url: str | None = None,
        selected_model: str | None = None,
        enable: bool = False,
    ) -> dict[str, Any]:
        entry = self._get_entry(provider_id)
        self.credentials.set_key(entry.provider_id, api_key)
        cur = self._effective_state(entry)
        self.store.save_provider_connection(
            provider_id=entry.provider_id,
            enabled=True if enable else bool(cur["enabled"]),
            selected_model=(selected_model or cur["selected_model"]).strip(),
            role=str(cur["role"]),
            base_url=(base_url or cur["base_url"]).strip(),
            last_status="saved_untested",
            last_error=None,
        )
        return self._effective_state(entry)

    def delete_key(self, provider_id: str) -> dict[str, Any]:
        entry = self._get_entry(provider_id)
        self.credentials.delete_key(entry.provider_id)
        cur = self._effective_state(entry)
        self.store.save_provider_connection(
            provider_id=entry.provider_id,
            enabled=False if entry.requires_api_key else bool(cur["enabled"]),
            selected_model=str(cur["selected_model"]),
            role=str(cur["role"]),
            base_url=str(cur["base_url"]),
            last_status="key_removed",
            last_error=None,
        )
        return self._effective_state(entry)

    def update_provider(
        self,
        provider_id: str,
        *,
        enabled: bool | None = None,
        selected_model: str | None = None,
        role: str | None = None,
        base_url: str | None = None,
    ) -> dict[str, Any]:
        entry = self._get_entry(provider_id)
        cur = self._effective_state(entry)
        new_enabled = bool(cur["enabled"]) if enabled is None else bool(enabled)
        if new_enabled and entry.requires_api_key and not cur["has_key"]:
            raise ValueError(
                f"Add an API key for {entry.display_name} before turning it ON."
            )
        new_role = str(cur["role"]) if role is None else role.strip().lower()
        if new_role not in VALID_ROLES:
            raise ValueError(f"Invalid role '{role}'. Allowed: {', '.join(VALID_ROLES)}.")
        new_base = str(cur["base_url"]) if base_url is None else base_url.strip()
        if new_base and not new_base.startswith(("http://", "https://")):
            raise ValueError("Base URL must start with http:// or https://.")
        new_model = str(cur["selected_model"]) if selected_model is None else selected_model.strip()

        # Keep only one explicit "primary" provider when user promotes one
        if new_role == "primary":
            for other in PROVIDER_CATALOG:
                if other.provider_id != entry.provider_id:
                    other_state = self._effective_state(other)
                    if other_state["role"] == "primary":
                        self.store.save_provider_connection(
                            provider_id=other.provider_id,
                            enabled=bool(other_state["enabled"]),
                            selected_model=str(other_state["selected_model"]),
                            role="general",
                            base_url=str(other_state["base_url"]),
                            last_status=str(other_state["last_status"]),
                            last_error=other_state["last_error"],
                        )

        self.store.save_provider_connection(
            provider_id=entry.provider_id,
            enabled=new_enabled,
            selected_model=new_model or entry.default_model,
            role=new_role,
            base_url=new_base or entry.default_base_url,
            last_status=str(cur["last_status"]),
            last_error=cur["last_error"],
        )
        return self._effective_state(entry)

    def _build_client(self, entry: ProviderCatalogEntry) -> tuple[LLMProvider, str]:
        state = self._effective_state(entry)
        base_url = str(state["base_url"]).rstrip("/")
        model = str(state["selected_model"])
        key, _ = self.credentials.get_key(entry.provider_id, env_fallback=self._env_key(entry.provider_id))

        if entry.provider_id == "ollama":
            return OllamaProvider(base_url), model
        if entry.provider_id == "anthropic":
            return AnthropicProvider(api_key=key, base_url=base_url, default_model=model), model
        if entry.provider_id == "gemini":
            return GeminiProvider(api_key=key, base_url=base_url, default_model=model), model
        return (
            OpenAICompatibleProvider(
                provider_name=entry.provider_id,
                base_url=base_url,
                api_key=key,
                default_model=model,
            ),
            model,
        )

    async def test_provider(self, provider_id: str) -> dict[str, Any]:
        entry = self._get_entry(provider_id)
        state = self._effective_state(entry)
        now = datetime.now(timezone.utc).isoformat()
        base_url = str(state["base_url"]).rstrip("/")
        key, _ = self.credentials.get_key(entry.provider_id, env_fallback=self._env_key(entry.provider_id))

        if entry.requires_api_key and not key:
            err = f"No API key saved for {entry.display_name}."
            self.store.save_provider_connection(
                provider_id=entry.provider_id,
                enabled=False,
                selected_model=str(state["selected_model"]),
                role=str(state["role"]),
                base_url=base_url,
                last_tested_at=now,
                last_status="missing_key",
                last_error=err,
            )
            return {"ok": False, "error": err, "models": [], "provider": self._effective_state(entry)}

        discovered: list[str] = []
        ok = False
        err: str | None = None
        try:
            if entry.provider_id == "ollama":
                prov = OllamaProvider(base_url)
                ok, _ = await prov.health_check()
                if ok:
                    ms = await prov.list_models()
                    discovered = [m.name for m in ms if m.available]
                else:
                    err = f"Ollama not reachable at {base_url}."
            elif entry.provider_id == "anthropic":
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        f"{base_url}/v1/models",
                        headers={
                            "x-api-key": key,
                            "anthropic-version": "2023-06-01",
                        },
                    )
                    if resp.status_code == 200:
                        ok = True
                        data = resp.json()
                        discovered = [str(m.get("id")) for m in (data.get("data") or []) if m.get("id")][:25]
                    else:
                        err = f"Anthropic returned HTTP {resp.status_code}."
            elif entry.provider_id == "gemini":
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        f"{base_url}/models",
                        params={"key": key},
                    )
                    if resp.status_code == 200:
                        ok = True
                        data = resp.json()
                        discovered = [
                            str(m.get("name", "")).removeprefix("models/")
                            for m in (data.get("models") or [])
                            if m.get("name")
                        ][:25]
                    else:
                        err = f"Gemini returned HTTP {resp.status_code}."
            else:
                headers = {"Authorization": f"Bearer {key}"} if key else {}
                async with httpx.AsyncClient(timeout=10.0, trust_env=not base_url.startswith("http://127.0.0.1")) as client:
                    resp = await client.get(f"{base_url}/models", headers=headers)
                    if resp.status_code == 200:
                        ok = True
                        data = resp.json()
                        discovered = [str(m.get("id")) for m in (data.get("data") or []) if m.get("id")][:25]
                    else:
                        err = f"{entry.display_name} returned HTTP {resp.status_code}."
        except Exception as exc:
            ok = False
            err = f"Connection check failed: {type(exc).__name__}"

        self.store.save_provider_connection(
            provider_id=entry.provider_id,
            enabled=bool(state["enabled"]),
            selected_model=str(state["selected_model"]),
            role=str(state["role"]),
            base_url=base_url,
            last_tested_at=now,
            last_status="connected" if ok else "failed",
            last_error=err,
        )
        updated = self._effective_state(entry)
        return {"ok": ok, "error": err, "models": discovered, "provider": updated}

    def get_active_chat_candidates(self) -> list[tuple[ProviderCatalogEntry, LLMProvider, str]]:
        """Return enabled+ready providers ordered: primary first, then cloud/local enabled."""
        states = [self._effective_state(e) for e in PROVIDER_CATALOG]
        active_states = [s for s in states if s["enabled"] and s["ready"]]
        # Prioritize user-chosen 'primary', then other enabled cloud providers, then ollama
        def _sort_key(s: dict[str, Any]) -> tuple[int, int]:
            role_rank = 0 if s["role"] == "primary" else (1 if s["role"] == "fast" else 2)
            local_rank = 0 if s["is_local"] else 1
            return (role_rank, local_rank)

        active_states.sort(key=_sort_key)
        out: list[tuple[ProviderCatalogEntry, LLMProvider, str]] = []
        for s in active_states:
            entry = CATALOG_MAP[str(s["provider_id"])]
            prov, model = self._build_client(entry)
            out.append((entry, prov, model))
        return out
