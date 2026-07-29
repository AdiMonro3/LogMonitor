import os
from typing import Optional

import certifi
from pydantic_settings import BaseSettings, SettingsConfigDict

# Point OpenSSL at certifi's CA bundle when the OS trust store isn't wired up for
# Python (common on macOS). Fixes TLS verification for outbound calls that use
# their own SSL context (aiohttp/Voyage, asyncpg). No-op if already configured
# or where the OS certs work (Linux/Docker).
os.environ.setdefault("SSL_CERT_FILE", certifi.where())


class Settings(BaseSettings):
    # --- HTTP / CORS ---
    # Browser origins allowed to call the API (the React frontend). Comma-separated
    # in the env; defaults cover the local Vite dev server.
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # --- Database ---
    # Async SQLAlchemy URL. Postgres (production target) uses the asyncpg driver,
    # e.g. postgresql+asyncpg://user:pass@host:5432/logmonitor. Falls back to a
    # local SQLite file so the app runs with zero external services.
    DATABASE_URL: str = "sqlite+aiosqlite:///./logmonitor.db"
    # Echo SQL to logs — handy in dev, far too noisy for production. Off by default.
    SQL_ECHO: bool = False

    # --- Cache / rate limiting (Redis) ---
    # Optional for now; features that need it degrade gracefully when unset.
    REDIS_URL: Optional[str] = None
    # Per-API-key ingestion rate limit (token bucket): max logs per window.
    RATE_LIMIT_MAX: int = 1000
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # --- AI (Anthropic) ---
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL: str = "claude-sonnet-4-6"
    # How often the anomaly-detection worker runs.
    ANOMALY_SCAN_INTERVAL_SECONDS: int = 60

    # --- Alerting (Slack) ---
    SLACK_WEBHOOK_URL: Optional[str] = None
    # Suppress duplicate alerts for the same service within this window.
    ALERT_DEDUP_WINDOW_SECONDS: int = 600

    # --- Embeddings (Voyage AI) for semantic log search ---
    # Optional: when unset, /search falls back to Claude NL->filters (or 503).
    VOYAGE_AI_API: Optional[str] = None
    VOYAGE_MODEL: str = "voyage-3.5"
    # Must match the pgvector column dimension; voyage-3.5 emits 1024.
    EMBEDDING_DIM: int = 1024

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
