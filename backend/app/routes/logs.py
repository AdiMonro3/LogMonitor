"""Log query endpoint — tenant-scoped, filterable, paginated reads."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.model.log import LogLevel
from app.routes.deps import get_current_tenant_id, get_db
from app.schemas.log import LogRead
from app.services import log as log_svc

router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("", response_model=list[LogRead])
async def list_logs(
    level: Optional[LogLevel] = None,
    source: Optional[str] = None,
    request_id: Optional[str] = None,
    start: Optional[datetime] = Query(default=None, description="Inclusive lower bound on event time"),
    end: Optional[datetime] = Query(default=None, description="Exclusive upper bound on event time"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    tenant_id: int = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db),
) -> list[LogRead]:
    """List the current tenant's logs, newest first, with optional filters."""
    logs = await log_svc.list_logs(
        db,
        tenant_id,
        level=level,
        source=source,
        request_id=request_id,
        start=start,
        end=end,
        limit=limit,
        offset=offset,
    )
    return [LogRead.model_validate(log) for log in logs]
