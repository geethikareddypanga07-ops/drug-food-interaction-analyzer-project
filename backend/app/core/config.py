import json
import os
import secrets
from typing import List


def _normalize_database_url(raw_url: str) -> str:
    """Normalizes Render's postgres:// URL to SQLAlchemy's postgresql:// scheme."""
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def _parse_cors_origins(raw_origins: str) -> List[str]:
    """Parses comma-separated or JSON-array CORS origins while preserving local dev origins."""
    local_defaults = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
    cleaned = (raw_origins or "").strip()
    configured: List[str] = []
    if cleaned:
        if cleaned.startswith("["):
            try:
                parsed = json.loads(cleaned)
                if isinstance(parsed, list):
                    configured = [str(item).strip().rstrip("/") for item in parsed if str(item).strip()]
            except json.JSONDecodeError:
                configured = []
        if not configured:
            configured = [item.strip().rstrip("/") for item in cleaned.split(",") if item.strip()]

    frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    if frontend_url:
        configured.append(frontend_url)

    # Deduplicate while preserving order
    return list(dict.fromkeys(configured + local_defaults))


def _resolve_secret_key() -> str:
    """Loads SECRET_KEY from env; enforces it in production and uses an ephemeral key in local dev."""
    env_secret = os.getenv("SECRET_KEY", "").strip()
    if env_secret:
        return env_secret

    is_prod = (
        os.getenv("ENVIRONMENT", "").strip().lower() == "production"
        or os.getenv("RENDER", "").strip().lower() in ("1", "true", "yes")
    )
    if is_prod:
        raise RuntimeError(
            "SECRET_KEY environment variable must be set in production."
        )
    return secrets.token_urlsafe(32)


class Settings:
    PROJECT_NAME: str = "FOOD x DRUG MOLECULAR INTELLIGENCE"
    VERSION: str = "2.4.0-scientific"
    API_V1_STR: str = "/api"
    SECRET_KEY: str = _resolve_secret_key()
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # Database URL: reads DATABASE_URL from env; defaults to SQLite for local dev
    DATABASE_URL: str = _normalize_database_url(
        os.getenv("DATABASE_URL", "sqlite:///./food_drug_intelligence.db")
    )

    # CORS Origins: reads CORS_ORIGINS / FRONTEND_URL from env while preserving localhost origins
    CORS_ORIGINS: List[str] = _parse_cors_origins(os.getenv("CORS_ORIGINS", ""))

    # Model settings
    MODEL_ENVIRONMENT: str = "TRAINED MODEL (18-MOE RDKit + XGBoost + SHAP)"
    MODEL_VERSION: str = "v2.4.1-rc"

    # External Evidence API settings (stored strictly on backend via environment variables)
    NCBI_API_KEY: str = os.getenv("NCBI_API_KEY", "")
    OPENFDA_API_KEY: str = os.getenv("OPENFDA_API_KEY", "")
    EVIDENCE_REQUEST_TIMEOUT: float = float(os.getenv("EVIDENCE_REQUEST_TIMEOUT", "6.0"))
    EVIDENCE_CACHE_TTL_SECONDS: int = int(os.getenv("EVIDENCE_CACHE_TTL_SECONDS", "900"))


settings = Settings()
