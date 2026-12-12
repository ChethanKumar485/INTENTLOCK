"""Application configuration for IntentLock (BriefReady Engine) — Local & Vercel Serverless."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from dotenv import load_dotenv

_DB_ENV_CANDIDATES: Tuple[str, ...] = (
    "DATABASE_URL",
    "POSTGRES_URL",
    "POSTGRES_PRISMA_URL",
    "DATABASE_URL_UNPOOLED",
    "POSTGRES_URL_NON_POOLING",
)


def _is_production_env() -> bool:
    return bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV") or os.getenv("ENVIRONMENT") == "production")


# Load local .env.local / .env files outside production & pytest without overriding OS variables
if not _is_production_env() and not os.getenv("PYTEST_CURRENT_TEST") and "pytest" not in sys.modules:
    _PROJECT_ROOT = Path(__file__).resolve().parents[2]
    for _env_file in (_PROJECT_ROOT / ".env.local", _PROJECT_ROOT / ".env"):
        if _env_file.exists():
            load_dotenv(_env_file, override=False)


def _resolve_sqlite_path() -> str:
    explicit = os.getenv("INTENTLOCK_DB_PATH", "").strip()
    if explicit:
        return explicit
    if _is_production_env():
        return "/tmp/intentlock.db"
    return str(Path(__file__).resolve().parents[2] / "data" / "intentlock.db")


def resolve_database_config() -> Tuple[str, str]:
    """Return (database_url, source_env_var_name) checking all standard Postgres URL env vars."""
    for var in _DB_ENV_CANDIDATES:
        val = os.getenv(var, "").strip()
        if val and val != "[SENSITIVE]":
            return val, var
    return "", ""


def _resolve_database_url() -> str:
    url, _ = resolve_database_config()
    return url


def _resolve_ollama_url() -> str:
    explicit = os.getenv("OLLAMA_BASE_URL", "").strip()
    if explicit:
        return explicit
    # Never fall back to localhost in Vercel/production serverless environments
    if _is_production_env():
        return ""
    return "http://127.0.0.1:11434"


def _resolve_cors_origins() -> List[str]:
    origins: List[str] = []
    env_origins = os.getenv("INTENTLOCK_CORS_ORIGINS") or os.getenv("BRIEFREADY_CORS_ORIGINS") or ""
    if env_origins.strip():
        origins.extend([o.strip() for o in env_origins.split(",") if o.strip()])

    # Include Vercel deployment and production domain URLs automatically
    for var in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        val = os.getenv(var, "").strip()
        if val:
            url = val if val.startswith("http") else f"https://{val}"
            if url not in origins:
                origins.append(url)

    # Local development origins only outside production
    if not _is_production_env() and not origins:
        origins.extend([
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ])
    return origins


@dataclass
class ReadinessThresholds:
    """Configurable Scope Readiness Score band thresholds."""

    not_ready_max: int = 39
    clarification_required_max: int = 69
    nearly_ready_max: int = 89
    ready_min: int = 90


@dataclass
class Settings:
    """Runtime settings loaded from environment variables with safe serverless defaults."""

    app_name: str = "IntentLock"
    engine_name: str = "BriefReady Verification Engine"
    team_name: str = "Team Asterisk"
    tagline: str = "Capture Intent. Eliminate Assumptions."
    is_production: bool = field(default_factory=_is_production_env)
    max_input_chars: int = int(os.getenv("INTENTLOCK_MAX_INPUT_CHARS") or os.getenv("BRIEFREADY_MAX_INPUT_CHARS", "25000"))
    rate_limit_per_minute: int = int(os.getenv("INTENTLOCK_RATE_LIMIT_PER_MIN", "60"))
    ollama_base_url: str = field(default_factory=_resolve_ollama_url)
    ollama_api_key: str = os.getenv("OLLAMA_API_KEY", "").strip()
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    ollama_timeout_seconds: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "8.0"))
    cors_origins: List[str] = field(default_factory=_resolve_cors_origins)
    thresholds: ReadinessThresholds = field(default_factory=ReadinessThresholds)
    database_url: str = field(default_factory=_resolve_database_url)
    sqlite_path: str = field(default_factory=_resolve_sqlite_path)
    encryption_key: str = field(default_factory=lambda: os.getenv("INTENTLOCK_ENCRYPTION_KEY", "").strip())
    previous_encryption_keys: str = field(
        default_factory=lambda: os.getenv("INTENTLOCK_PREVIOUS_ENCRYPTION_KEYS", "").strip()
    )
    session_secret: str = field(default_factory=lambda: os.getenv("INTENTLOCK_SESSION_SECRET", "").strip())
    google_client_id: str = field(default_factory=lambda: os.getenv("GOOGLE_CLIENT_ID", "").strip())
    google_client_secret: str = field(default_factory=lambda: os.getenv("GOOGLE_CLIENT_SECRET", "").strip())
    microsoft_client_id: str = field(default_factory=lambda: os.getenv("MICROSOFT_CLIENT_ID", "").strip())
    microsoft_client_secret: str = field(default_factory=lambda: os.getenv("MICROSOFT_CLIENT_SECRET", "").strip())
    microsoft_tenant: str = field(default_factory=lambda: (os.getenv("MICROSOFT_TENANT_ID") or "common").strip())
    oauth_redirect_base_url: str = field(default_factory=lambda: os.getenv("OAUTH_REDIRECT_BASE_URL", "").strip())
    classification_confidence_threshold: float = float(
        os.getenv("INTENTLOCK_CLASSIFICATION_CONFIDENCE_THRESHOLD", "0.72")
    )
    email_sync_max_messages: int = int(os.getenv("INTENTLOCK_EMAIL_SYNC_MAX_MESSAGES", "50"))


settings = Settings()
