"""Application settings. Everything secret comes from the environment, never from source code."""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ASTRO_", env_file=PROJECT_ROOT / ".runtime" / "backend.env", extra="ignore")

    environment: Literal["development", "testing", "production"] = "development"
    app_version: str = "1.0.0"

    # Database. The API and worker use a restricted role; migrations use the owner role.
    database_url: str = "postgresql+psycopg://astro_app@127.0.0.1:55432/astrolaabh"
    database_owner_url: str | None = None

    # Secrets
    jwt_secret: SecretStr = SecretStr("")
    storage_key: SecretStr = SecretStr("")  # base64, 32 bytes, encrypts uploaded files at rest

    # Sessions
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    # Paths
    storage_dir: Path = PROJECT_ROOT / ".runtime" / "storage"
    temp_dir: Path = PROJECT_ROOT / ".runtime" / "tmp"
    models_dir: Path = PROJECT_ROOT / "models"
    datasets_dir: Path = PROJECT_ROOT / "datasets"
    fonts_dir: Path = PROJECT_ROOT / "backend" / "app" / "assets" / "fonts"

    # Upload limits. Published to the app through /system/limits.
    max_images_per_upload: int = 12
    max_image_mb: int = 15
    max_text_mb: int = 10
    max_document_mb: int = 25
    max_recording_mb: int = 300
    max_recording_minutes: int = 60
    max_messages: int = 1500

    # Rate limits, requests per minute per client
    rate_login: int = 10
    rate_upload: int = 20
    rate_default: int = 240

    # Language model
    llama_server: Path = PROJECT_ROOT / ".toolchain" / "llama" / "llama-server.exe"
    llm_url: str | None = None  # set to use an already running llama-server or vLLM endpoint on your own servers
    llm_model_file: str = "llm/Qwen3.5-2B-Q4_K_M.gguf"
    llm_model_id: str = "llm-qwen3.5-2b"
    llm_port: int = 55480
    llm_context: int = 8192
    llm_threads: int = 0  # 0 = physical performance and efficiency cores
    llm_gpu_layers: int = 0
    llm_timeout_seconds: int = 900
    llm_idle_seconds: int = 180

    # Speech
    asr_model: str = "auto"  # auto (by memory) | hinglish-apex | hinglish-swift | whisper-small
    asr_threads: int = 0
    asr_device: str = "cpu"
    asr_compute_type: str = "int8"
    asr_beam_size: int = 2
    speaker_threshold: float = 0.65  # lower = more speakers

    retrieval_dense: bool = True

    # Optional services
    clamav_host: str | None = None
    clamav_port: int = 3310
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    google_redirect_uri: str | None = None

    # Operations
    worker_poll_seconds: float = 1.0
    job_heartbeat_seconds: int = 20
    job_stale_seconds: int = 180
    default_retention_days: int = 365
    log_level: str = "INFO"

    cors_origins: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _require_secrets(self) -> "Settings":
        if len(self.jwt_secret.get_secret_value()) < 32:
            raise ValueError("ASTRO_JWT_SECRET must be set to at least 32 random characters")
        try:
            key = base64.b64decode(self.storage_key.get_secret_value(), validate=True)
        except Exception as exc:
            raise ValueError("ASTRO_STORAGE_KEY must be base64") from exc
        if len(key) != 32:
            raise ValueError("ASTRO_STORAGE_KEY must decode to exactly 32 bytes")
        return self

    @property
    def storage_key_bytes(self) -> bytes:
        return base64.b64decode(self.storage_key.get_secret_value())


@lru_cache
def get_settings() -> Settings:
    return Settings()
