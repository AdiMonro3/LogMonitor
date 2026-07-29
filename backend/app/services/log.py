"""Log ingestion and query logic.

``tenant_id`` is always supplied by the caller (derived from the authenticating
API key) and never trusted from the request body. Queries lean on the indexes
defined on the ``logs`` table (tenant_id, timestamp, level, source, request_id).

On ingest, message embeddings are back-filled best-effort (when Voyage is
configured) to power semantic search — an embedding failure never blocks a log
from being stored.
"""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import embed_documents
from app.model.log import Log, LogLevel
from app.schemas.log import LogBatchCreate, LogCreate

logger = logging.getLogger(__name__)


async def _attach_embeddings(db: AsyncSession, logs: list[Log]) -> None:
    """Best-effort: embed each log's message and set `.embedding` in place.

    No-op when embeddings aren't configured; swallows errors so ingestion is
    never blocked by the embedding provider being slow or down.
    """
    if not logs:
        return
    # Vector storage only exists on Postgres (pgvector); on SQLite the column is
    # Text and can't hold a vector, so skip embedding there entirely.
    if db.bind is None or db.bind.dialect.name != "postgresql":
        return
    try:
        vectors = await embed_documents([log.message for log in logs])
    except Exception:  # noqa: BLE001 - embeddings are optional, never fatal
        logger.exception("embedding %d logs failed; storing without vectors", len(logs))
        return
    if vectors is None:
        return
    for log, vector in zip(logs, vectors):
        log.embedding = vector


async def create_log(db: AsyncSession, tenant_id: int, data: LogCreate) -> Log:
    """Persist a single log line for a tenant."""
    log = Log(
        tenant_id=tenant_id,
        timestamp=data.timestamp,
        level=data.level,
        source=data.source,
        message=data.message,
        request_id=data.request_id,
        meta=data.meta,
    )
    await _attach_embeddings(db, [log])
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return log


async def create_logs_batch(
    db: AsyncSession, tenant_id: int, data: LogBatchCreate
) -> list[Log]:
    """Bulk-ingest a batch of logs in a single transaction (the hot path)."""
    logs = [
        Log(
            tenant_id=tenant_id,
            timestamp=item.timestamp,
            level=item.level,
            source=item.source,
            message=item.message,
            request_id=item.request_id,
            meta=item.meta,
        )
        for item in data.logs
    ]
    await _attach_embeddings(db, logs)  # one embedding call for the whole batch
    db.add_all(logs)
    await db.commit()
    for log in logs:
        await db.refresh(log)
    return logs


def _apply_filters(
    stmt: Select,
    *,
    level: Optional[LogLevel],
    source: Optional[str],
    request_id: Optional[str],
    contains: Optional[str],
    start: Optional[datetime],
    end: Optional[datetime],
) -> Select:
    """Apply the shared optional filters (used by both list and semantic search)."""
    if level is not None:
        stmt = stmt.where(Log.level == level)
    if source is not None:
        stmt = stmt.where(Log.source == source)
    if request_id is not None:
        stmt = stmt.where(Log.request_id == request_id)
    if contains:
        stmt = stmt.where(Log.message.ilike(f"%{contains}%"))
    if start is not None:
        stmt = stmt.where(Log.timestamp >= start)
    if end is not None:
        stmt = stmt.where(Log.timestamp < end)
    return stmt


async def list_logs(
    db: AsyncSession,
    tenant_id: int,
    *,
    level: Optional[LogLevel] = None,
    source: Optional[str] = None,
    request_id: Optional[str] = None,
    contains: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Log]:
    """Tenant-scoped, filtered log query ordered by event time (newest first).

    All filters are optional and combine with AND. ``start``/``end`` bound the
    log's ``timestamp`` (inclusive lower, exclusive upper); ``contains`` is a
    case-insensitive substring match on the message.
    """
    stmt = _apply_filters(
        select(Log).where(Log.tenant_id == tenant_id),
        level=level, source=source, request_id=request_id,
        contains=contains, start=start, end=end,
    )
    stmt = stmt.order_by(Log.timestamp.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def semantic_search(
    db: AsyncSession,
    tenant_id: int,
    query_embedding: list[float],
    *,
    level: Optional[LogLevel] = None,
    source: Optional[str] = None,
    request_id: Optional[str] = None,
    contains: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    limit: int = 100,
) -> list[Log]:
    """Tenant-scoped nearest-neighbour search over message embeddings (Postgres/
    pgvector), ordered by cosine distance. Optional structured filters narrow the
    candidate set first (the NL->SQL half of the two-step search)."""
    stmt = _apply_filters(
        select(Log).where(Log.tenant_id == tenant_id, Log.embedding.isnot(None)),
        level=level, source=source, request_id=request_id,
        contains=contains, start=start, end=end,
    )
    stmt = stmt.order_by(Log.embedding.cosine_distance(query_embedding)).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_log(db: AsyncSession, tenant_id: int, log_id: int) -> Optional[Log]:
    """Fetch one of a tenant's logs by id, or ``None`` if not found/owned."""
    result = await db.execute(
        select(Log).where(Log.id == log_id, Log.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()
