import ssl
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import certifi
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

# libpq query params that asyncpg does not accept as connect kwargs. They're
# stripped from the URL and translated into connect_args below.
_LIBPQ_ONLY_PARAMS = {"sslmode", "channel_binding", "options", "target_session_attrs"}


def _build_engine_args(url: str) -> tuple[str, dict]:
    """Normalize a DB URL for the async driver and derive connect_args.

    - Rewrites `postgres://` / `postgresql://` to use the asyncpg driver.
    - Strips libpq-only query params (sslmode, channel_binding, …) that asyncpg
      rejects, translating an `sslmode` that requires TLS into `ssl=True`.
    - Disables the prepared-statement cache for Postgres, so the app works
      behind transaction-mode poolers like Neon/pgbouncer.
    Non-Postgres URLs (e.g. SQLite) pass through unchanged.
    """
    if url and url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)

    if url and url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1) 

    if "+asyncpg" not in url:
        return url, {}

    parts = urlsplit(url)
    kept = []
    requires_ssl = False

    for key, value in parse_qsl(parts.query):
        if key in _LIBPQ_ONLY_PARAMS:
            if key == "sslmode" and value not in ("disable", "allow"):
                requires_ssl = True
            continue
        kept.append((key, value))
    url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment))

    connect_args: dict = {"statement_cache_size": 0}  # pooler-safe (no prepared stmts)
    if requires_ssl:
        # Verify against certifi's CA bundle — the OS trust store isn't always
        # wired up for Python (common on macOS), which breaks a bare ssl=True.
        connect_args["ssl"] = ssl.create_default_context(cafile=certifi.where())
    return url, connect_args


_url, _connect_args = _build_engine_args(settings.DATABASE_URL)

engine = create_async_engine(
        _url, 
        echo=settings.SQL_ECHO,
        connect_args=_connect_args
    )

async_session = async_sessionmaker(
            engine, 
            class_=AsyncSession, 
            expire_on_commit=False
        )