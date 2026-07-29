"""Anomaly read endpoints — tenant-scoped list and detail.

Anomalies are produced by the background detection worker (never created via the
API), so this router is read-only. Detail eager-loads the contributing logs and
the alerts fanned out from the anomaly.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.anomaly import AnomalySeverity
from app.routes.deps import get_current_tenant_id, get_db
from app.schemas.alert import AlertRead
from app.schemas.anomaly import AnomalyRead
from app.schemas.log import LogRead
from app.services import anomaly as anomaly_svc

router = APIRouter(prefix="/anomalies", tags=["anomalies"])


class AnomalyDetail(AnomalyRead):
    """An anomaly plus the logs that produced it and the alerts it fired."""

    logs: list[LogRead]
    alerts: list[AlertRead]


@router.get("", response_model=list[AnomalyRead])
async def list_anomalies(
    severity: Optional[AnomalySeverity] = None,
    service: Optional[str] = None,
    start: Optional[datetime] = Query(default=None, description="Inclusive lower bound on detection time"),
    end: Optional[datetime] = Query(default=None, description="Exclusive upper bound on detection time"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> list[AnomalyRead]:
    """List the current tenant's anomalies, newest first, with optional filters."""
    anomalies = await anomaly_svc.list_anomalies(
        db,
        tenant_id,
        severity=severity,
        service=service,
        start=start,
        end=end,
        limit=limit,
        offset=offset,
    )
    return [AnomalyRead.model_validate(a) for a in anomalies]


@router.get("/{anomaly_id}", response_model=AnomalyDetail)
async def get_anomaly(
    anomaly_id: int,
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> AnomalyDetail:
    """Fetch one anomaly with its contributing logs and alerts. (Not owned -> 404.)"""
    anomaly = await anomaly_svc.get_anomaly(db, tenant_id, anomaly_id)
    if anomaly is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"anomaly {anomaly_id} not found",
        )
    return AnomalyDetail(
        **AnomalyRead.model_validate(anomaly).model_dump(),
        logs=[LogRead.model_validate(log) for log in anomaly.logs],
        alerts=[AlertRead.model_validate(alert) for alert in anomaly.alerts],
    )
