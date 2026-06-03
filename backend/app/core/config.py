"""Application configuration.

All settings are sourced from environment variables (12-factor). See `.env.example`
at the repository root for the full list and safe defaults for local self-testing.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- General ---
    environment: Literal["development", "production", "test"] = "development"
    debug: bool = False
    project_name: str = "Customer Recognition System"
    api_v1_prefix: str = "/api/v1"

    # --- Database ---
    database_url: str = "postgresql+psycopg://crs:crs@localhost:5432/crs"

    # --- Auth / JWT ---
    # 32+ byte random secret. Generate with: openssl rand -hex 32
    jwt_secret: str = "change-me-dev-secret-do-not-use-in-production-0123456789ab"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 14

    # --- Encryption at rest ---
    # Base64-encoded 32-byte master key for AES-256-GCM envelope encryption.
    # Generate with: python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"
    encryption_master_key: str = ""

    # --- CORS / CSRF ---
    cors_origins: list[str] = Field(default_factory=lambda: ["https://localhost"])
    csrf_secret: str = "change-me-dev-csrf-secret"

    # --- Rate limiting ---
    rate_limit_default: str = "120/minute"
    rate_limit_login: str = "10/minute"

    # --- Recognition thresholds (cosine similarity, 0..1) ---
    # Bias hard against false positives: a high "likely" bar.
    threshold_likely: float = 0.90
    threshold_possible: float = 0.70
    # Below this we treat a result as "no meaningful match" (Unknown).
    threshold_unknown_floor: float = 0.45

    # --- Camera / worker ---
    # "0" selects the default local webcam. May also be an RTSP/ONVIF URL.
    camera_source: str = "0"
    camera_source_2: str = ""
    frame_sample_fps: float = 4.0
    detection_min_face_px: int = 80
    # Cooldown so the same person does not spam identical detection events.
    detection_dedupe_seconds: float = 5.0

    # --- Recognition engine ---
    insightface_model: str = "buffalo_l"
    insightface_root: str = "~/.insightface"
    # Force the deterministic stub embedder (used in CI/tests). When false, the engine
    # uses InsightFace if importable and otherwise logs a warning and uses the stub.
    use_stub_embedder: bool = False

    # --- Retention ---
    retention_years: int = 5
    retention_sweep_hour_utc: int = 3  # daily sweep time

    # --- Seed admin (created on first migration/boot if absent) ---
    seed_admin_email: str = "admin@example.com"
    seed_admin_password: str = "ChangeMe!2026"

    # --- Worker → API internal channel ---
    # Shared secret the camera worker uses to ask the API to broadcast a detection to
    # connected dashboards over WebSocket. Set to a random value in production.
    worker_ingest_token: str = "change-me-dev-worker-token"
    api_internal_url: str = "http://localhost:8000"

    # --- OCR (optional) ---
    ocr_enabled: bool = False

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
