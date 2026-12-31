"""Application settings loaded from environment variables (.env).

All secrets stay strictly in environment variables and are never logged or sent to clients.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _resolve_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


@dataclass(frozen=True)
class Settings:
    app_env: str
    backend_host: str
    backend_port: int
    cors_origins: tuple[str, ...]
    database_url: str
    auth_mode: str  # "supabase" | "local"
    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str
    supabase_jwt_secret: str
    local_jwt_secret: str
    llm_provider: str  # "gemini" | "openai_compatible" | "none"
    llm_timeout_seconds: float
    gemini_api_key: str
    gemini_model: str
    openai_api_key: str
    openai_base_url: str
    openai_model: str
    ml_model_path: Path
    ml_metadata_path: Path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    cors_origins = tuple(o.strip() for o in cors_raw.split(",") if o.strip())

    database_url = os.getenv("DATABASE_URL", "").strip()
    auth_mode = os.getenv("AUTH_MODE", "supabase").strip().lower()
    if auth_mode not in {"supabase", "local"}:
        raise RuntimeError(f"Unsupported AUTH_MODE '{auth_mode}'. Expected 'supabase' or 'local'.")

    local_jwt_secret = os.getenv("LOCAL_JWT_SECRET", "").strip()
    if auth_mode == "local" and len(local_jwt_secret) < 16:
        raise RuntimeError("LOCAL_JWT_SECRET (>= 16 chars) is required when AUTH_MODE=local.")

    return Settings(
        app_env=os.getenv("APP_ENV", "development").strip().lower(),
        backend_host=os.getenv("BACKEND_HOST", "127.0.0.1").strip(),
        backend_port=int(os.getenv("BACKEND_PORT", "8001")),
        cors_origins=cors_origins,
        database_url=database_url,
        auth_mode=auth_mode,
        supabase_url=os.getenv("SUPABASE_URL", "").strip().rstrip("/"),
        supabase_anon_key=os.getenv("SUPABASE_ANON_KEY", "").strip(),
        supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
        supabase_jwt_secret=os.getenv("SUPABASE_JWT_SECRET", "").strip(),
        local_jwt_secret=local_jwt_secret,
        llm_provider=os.getenv("LLM_PROVIDER", "gemini").strip().lower(),
        llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "8")),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        ml_model_path=_resolve_path(os.getenv("ML_MODEL_PATH", "ml/models/triage_model.joblib")),
        ml_metadata_path=_resolve_path(os.getenv("ML_METADATA_PATH", "ml/models/model_metadata.json")),
    )


def clear_settings_cache() -> None:
    get_settings.cache_clear()
