"""Application configuration loaded from environment variables or .env."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven settings with strict local-first privacy defaults."""

    model_config = SettingsConfigDict(
        env_prefix="AURA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    data_dir: Path = Path("data/local")
    upload_dir: Path = Path("data/documents")
    max_upload_mb: int = Field(default=10, ge=1, le=100)

    ollama_base_url: str = "http://127.0.0.1:11434"
    default_local_model: str = "qwen2.5-coder:3b"
    model_timeout_seconds: float = Field(default=60.0, ge=5.0, le=300.0)

    allow_cloud_models: bool = False
    require_cloud_consent: bool = True
    require_api_auth: bool = True

    cloud_provider_name: str = "openai-compatible"
    cloud_base_url: str = "https://api.openai.com/v1"
    cloud_api_key: str = ""
    cloud_model: str = "gpt-4o-mini"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Estimated grid carbon intensity (kg CO2 per kWh; clearly disclosed as ESTIMATE)
    grid_carbon_intensity_kg_per_kwh: float = Field(default=0.475, ge=0.0, le=2.0)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def db_path(self) -> Path:
        return self.data_dir / "aura.db"

    @property
    def session_token_path(self) -> Path:
        return self.data_dir / ".session_token"

    @property
    def cloud_configured(self) -> bool:
        return bool(
            (self.cloud_api_key.strip() and self.cloud_base_url.strip())
            or self.anthropic_api_key.strip()
            or self.gemini_api_key.strip()
        )

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
