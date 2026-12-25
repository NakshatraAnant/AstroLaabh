"""Application settings. Everything secret comes from the environment, never from source code."""
from __future__ import annotations

import base64
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ASTRO_", env_file=PROJECT_ROOT / ".runtime" / "backend.env", extra="ignore")

    environment: Literal["development", "testing", "production"] = "development"  # production refuses sample data and hides the API description page
    app_version: str = "1.0.0"  # shown in the app and in reports

    # Database. The API and worker use a restricted role; migrations use the owner role.
    database_url: str = "postgresql+psycopg://astro_app@127.0.0.1:55432/astrolaabh"  # the restricted login of the API and the worker
    database_owner_url: str | None = None  # the owner's login, only for database changes and backups

    # Secrets
    jwt_secret: SecretStr = SecretStr("")  # at least 32 random characters, signs the short-lived access tokens
    storage_key: SecretStr = SecretStr("")  # 32 random bytes as base64, encrypts uploaded files and backups; keep a copy in a safe place

    # Sessions
    access_token_minutes: int = 15  # after this the app fetches a new one by itself
    refresh_token_days: int = 14  # people who do not open the app for this long sign in again
    max_failed_logins: int = 5  # then the account is locked for a while
    lockout_minutes: int = 15  # how long

    # Paths
    storage_dir: Path = PROJECT_ROOT / ".runtime" / "storage"  # uploaded files, encrypted
    temp_dir: Path = PROJECT_ROOT / ".runtime" / "tmp"  # working copies, removed after each step
    models_dir: Path = PROJECT_ROOT / "models"  # AI models
    datasets_dir: Path = PROJECT_ROOT / "datasets"  # labelled test conversations
    fonts_dir: Path = PROJECT_ROOT / "backend" / "app" / "assets" / "fonts"  # for the PDF reports

    # Upload limits. Published to the app through /system/limits.
    max_images_per_upload: int = 12  # screenshots of one conversation
    max_image_mb: int = 15  # each screenshot
    max_text_mb: int = 10  # exported chats and transcripts
    max_document_mb: int = 25  # PDF and knowledge documents
    max_recording_mb: int = 300  # audio and video
    max_recording_minutes: int = 60  # audio and video
    max_messages: int = 1500  # in one conversation

    # Rate limits, requests per minute per client
    rate_login: int = 10  # sign-ins
    rate_upload: int = 20  # new conversations
    rate_default: int = 240  # everything else

    # Language model
    language_model: bool = True  # false = analyse with the fixed rules only; every report then says so
    llama_server: Path = PROJECT_ROOT / ".toolchain" / "llama" / ("llama-server.exe" if os.name == "nt" else "llama-server")  # the program that runs the language model
    llm_url: str | None = None  # set to use a llama.cpp server that runs elsewhere, for example with a graphics card
    llm_api_key: SecretStr | None = None  # the key of that server
    llm_model: str = "auto"  # auto (by memory) | llm-qwen3.5-4b | llm-qwen3.5-2b; with ASTRO_LLM_URL, the name of the model that server runs. Written into every report
    llm_port: int = 55480  # only reachable from the same computer
    llm_context: int = 8192  # tokens; longer conversations are read in overlapping parts
    llm_memory_mb: int = 1024  # room in which the model keeps the parts it has read, so that it need not read them again. 0 = none
    llm_threads: int = 0  # 0 = physical performance and efficiency cores
    llm_gpu_layers: int = 0  # 99 = the whole model on the graphics card
    llm_timeout_seconds: int = 900  # longest wait for one answer
    llm_idle_seconds: int = 180  # then all models are unloaded and their memory is free again

    # Speech
    asr_model: str = "auto"  # auto (by memory) | hinglish-apex | hinglish-swift | whisper-small
    asr_threads: int = 0  # 0 = chosen by the number of cores
    asr_device: str = "cpu"  # cpu or cuda
    asr_compute_type: str = "int8"  # int8 on a processor, float16 or int8_float16 on a graphics card
    asr_beam_size: int = 2  # higher = slower and slightly better
    speaker_threshold: float = 0.65  # lower = more speakers

    retrieval_dense: bool = True  # also search references by meaning, not only by words

    # Optional services
    clamav_host: str | None = None  # address of the virus scanner; when set, nothing is accepted unchecked
    clamav_port: int = 3310  # its port
    google_client_id: str | None = None  # Google Cloud sign-in client, for Google Meet import
    google_client_secret: SecretStr | None = None  # its secret
    google_redirect_uri: str | None = None  # https://<server>/api/v1/meet/callback

    # Operations
    worker_poll_seconds: float = 1.0  # how often the worker looks for new jobs
    job_heartbeat_seconds: int = 20  # how often a running job reports
    job_stale_seconds: int = 180  # a job without a report for this long is started again
    default_retention_days: int = 365  # conversations are deleted after this; can be changed in the app
    log_level: str = "INFO"  # DEBUG, INFO, WARNING or ERROR

    @model_validator(mode="after")
    def _require_secrets(self) -> Settings:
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
