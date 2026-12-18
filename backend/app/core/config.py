from typing import List, Optional, Union
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from pydantic import AnyHttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Publicly known development key (it is in the source code). Never valid outside dev/test.
_DEV_SECRET_KEY = "trademind-ai-super-secret-development-jwt-key-replace-in-production-2026"


def _normalize_postgres_url(url: str, driver: str) -> str:
    """Turn a plain postgres:// URL (as given by Render, Neon, Heroku...) into a SQLAlchemy URL.

    driver is "asyncpg" for the async engine or "psycopg2" for the sync engine.
    asyncpg does not understand libpq's ``sslmode`` parameter, so it is mapped to ``ssl``.
    Non-Postgres URLs (e.g. SQLite) and URLs that already name a driver are returned unchanged
    apart from the asyncpg ``sslmode`` fix.
    """
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = f"postgresql+{driver}://" + url[len(prefix):]
            break
    if url.startswith("postgresql+asyncpg://"):
        parts = urlsplit(url)
        query = [("ssl", v) if k == "sslmode" else (k, v) for k, v in parse_qsl(parts.query)]
        query = [(k, v) for k, v in query if k != "channel_binding"]
        url = urlunsplit(parts._replace(query=urlencode(query)))
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "TradeMind AI API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False  # Enable explicitly in local .env only (leaks error details + SQL echo)

    # Security
    SECRET_KEY: str = _DEV_SECRET_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./trademind.db"
    DATABASE_SYNC_URL: str = "sqlite:///./trademind.db"

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def _async_db_driver(cls, v: str) -> str:
        return _normalize_postgres_url(v, "asyncpg")

    @field_validator("DATABASE_SYNC_URL", mode="after")
    @classmethod
    def _sync_db_driver(cls, v: str) -> str:
        return _normalize_postgres_url(v, "psycopg2")

    # Redis Cache & Token Revocation
    REDIS_URL: str = "redis://localhost:6379/0"

    # Market Data Integration (Phase 4)
    MARKET_DATA_PROVIDER: str = "LIVE"  # LIVE, KITE, UPSTOX, SANDBOX
    MARKET_DATA_API_KEY: Optional[str] = None
    MARKET_DATA_API_SECRET: Optional[str] = None
    MARKET_DATA_ACCESS_TOKEN: Optional[str] = None
    MARKET_DATA_WEBSOCKET_ENABLED: bool = False
    MARKET_DATA_CACHE_TTL: int = 5  # Quote cache TTL in seconds
    MARKET_DATA_HISTORICAL_CACHE_TTL: int = 300  # Historical candle cache TTL in seconds
    MARKET_DATA_MAX_WS_SUBSCRIPTIONS_PER_USER: int = 50

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        # Never fall back to "*" (wildcard + credentials is unsafe); fail loudly instead.
        raise ValueError("CORS_ORIGINS must be a JSON list or a comma-separated list of origins")

    RATE_LIMIT_PER_MINUTE: int = 120

    # Initial account bootstrap. In production the demo user is never created and the
    # admin is only created when ADMIN_INITIAL_PASSWORD is provided.
    ADMIN_INITIAL_EMAIL: str = "admin@trademind.ai"
    ADMIN_INITIAL_PASSWORD: Optional[str] = None
    DEMO_USER_PASSWORD: Optional[str] = None

    @model_validator(mode="after")
    def _enforce_production_safety(self) -> "Settings":
        if self.ENVIRONMENT.lower() not in ("development", "test"):
            if self.SECRET_KEY == _DEV_SECRET_KEY or len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "SECRET_KEY must be set to a private random value (>= 32 chars) when "
                    f"ENVIRONMENT={self.ENVIRONMENT!r}. Generate one with: "
                    "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
                )
            if "*" in self.CORS_ORIGINS:
                raise ValueError("CORS_ORIGINS may not contain '*' outside development.")
        return self

    @property
    def is_dev_or_test(self) -> bool:
        return self.ENVIRONMENT.lower() in ("development", "test")


settings = Settings()
