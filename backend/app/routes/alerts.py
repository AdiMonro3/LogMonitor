"""Alert read endpoint — tenant-scoped list.

Alerts are created and dispatched by the background worker in response to
anomalies, so this router is read-only. The tenant is reached transitively
through the owning anomaly (alerts carry no tenant_id of their own).
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.alert import AlertStatus
from app.routes.deps import get_current_tenant_id, get_db
from app.schemas.alert import AlertRead
from app.services import alert as alert_svc

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertRead])
async def list_alerts(
    status: Optional[AlertStatus] = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> list[AlertRead]:
    """List the current tenant's alerts, newest first, optionally filtered by status."""
    alerts = await alert_svc.list_alerts(
        db, tenant_id, status=status, limit=limit, offset=offset
    )
    return [AlertRead.model_validate(a) for a in alerts]
