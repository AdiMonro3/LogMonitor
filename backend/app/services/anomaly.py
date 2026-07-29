"""Anomaly logic: recording detected anomalies and querying them.

Detection is real: :func:`detect_anomalies` groups a batch of logs by service
and asks Claude (via :mod:`app.ai.detector`) for a structured verdict per
service, persisting any findings. This module also owns read access. Anomalies
link to the logs that produced them via the ``anomaly_log`` many-to-many
association.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.model.anomaly import Anomaly, AnomalySeverity
from app.model.log import Log
from app.schemas.anomaly import AnomalyCreate


async def create_anomaly(
    db: AsyncSession, tenant_id: int, data: AnomalyCreate
) -> Anomaly:
    """Record an anomaly and link its contributing logs.

    Only logs belonging to ``tenant_id`` are linked — ids that don't match are
    silently ignored, so a tenant can never attach another tenant's logs.
    """
    anomaly = Anomaly(
        tenant_id=tenant_id,
        service=data.service,
        confidence=data.confidence,
        severity=data.severity,
        summary=data.summary,
    )

    if data.log_ids:
        result = await db.execute(
            select(Log).where(
                Log.id.in_(data.log_ids), Log.tenant_id == tenant_id
            )
        )
        anomaly.logs = list(result.scalars().all())

    db.add(anomaly)
    await db.commit()
    await db.refresh(anomaly)
    return anomaly


async def list_anomalies(
    db: AsyncSession,
    tenant_id: int,
    *,
    severity: Optional[AnomalySeverity] = None,
    service: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Anomaly]:
    """Tenant-scoped anomaly query ordered by detection time (newest first).

    ``start``/``end`` bound ``detected_at`` (inclusive lower, exclusive upper).
    """
    stmt = select(Anomaly).where(Anomaly.tenant_id == tenant_id)
    if severity is not None:
        stmt = stmt.where(Anomaly.severity == severity)
    if service is not None:
        stmt = stmt.where(Anomaly.service == service)
    if start is not None:
        stmt = stmt.where(Anomaly.detected_at >= start)
    if end is not None:
        stmt = stmt.where(Anomaly.detected_at < end)

    stmt = stmt.order_by(Anomaly.detected_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_anomaly(
    db: AsyncSession, tenant_id: int, anomaly_id: int
) -> Optional[Anomaly]:
    """Fetch one of a tenant's anomalies with its logs and alerts eager-loaded,
    or ``None`` if not found/owned."""
    result = await db.execute(
        select(Anomaly)
        .where(Anomaly.id == anomaly_id, Anomaly.tenant_id == tenant_id)
        .options(selectinload(Anomaly.logs), selectinload(Anomaly.alerts))
    )
    return result.scalar_one_or_none()


async def detect_anomalies(
    db: AsyncSession, tenant_id: int, logs: list[Log]
) -> list[Anomaly]:
    """Run LLM anomaly detection over a batch of logs and persist any findings.

    Groups the batch by service and makes one Claude call per service (cost is
    O(services), not O(logs)). Each flagged service becomes a persisted
    :class:`Anomaly` linked to its contributing logs. Returns nothing when AI
    isn't configured or nothing looks anomalous.
    """
    from collections import defaultdict

    from app.ai.detector import analyze_service_logs

    by_service: dict[str, list[Log]] = defaultdict(list)
    for log in logs:
        by_service[log.source].append(log)

    created: list[Anomaly] = []
    for service, service_logs in by_service.items():
        verdict = await analyze_service_logs(service, service_logs)
        if verdict is None or not verdict.is_anomaly:
            continue
        anomaly = await create_anomaly(
            db,
            tenant_id,
            AnomalyCreate(
                service=service,
                confidence=verdict.confidence,
                severity=verdict.severity,
                summary=f"{verdict.pattern} — likely cause: {verdict.root_cause_hint}",
                log_ids=[log.id for log in service_logs],
            ),
        )
        created.append(anomaly)
    return created
