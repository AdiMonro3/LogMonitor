"""Log ingestion endpoints — the hot path any backend calls to ship logs.

The tenant is derived from the authenticating API key (never from the body), so
clients cannot spoof another tenant. Each call is rate limited per API key via
Redis (default 1000 logs/min); a batch consumes one token per log.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.model.api_key import ApiKey
from app.routes.deps import get_current_api_key, get_db
from app.schemas.log import LogBatchCreate, LogCreate, LogRead
from app.services import log as log_svc
from app.services.rate_limit import check_rate_limit

router = APIRouter(tags=["ingest"])


class BatchIngestResponse(BaseModel):
    ingested: int


async def _enforce_ingest_limit(api_key: ApiKey, cost: int) -> None:
    """Charge `cost` tokens against this key's ingest budget; 429 if over."""
    result = await check_rate_limit(get_redis(), f"ingest:{api_key.id}", cost=cost)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded ({result.limit} logs per window)",
            headers={"Retry-After": str(result.retry_after)},
        )


@router.post("/ingest", response_model=LogRead, status_code=status.HTTP_201_CREATED)
async def ingest_log(
    data: LogCreate,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
) -> LogRead:
    """Ingest a single log line for the authenticated tenant."""
    await _enforce_ingest_limit(api_key, cost=1)
    log = await log_svc.create_log(db, api_key.tenant_id, data)
    return LogRead.model_validate(log)


@router.post(
    "/ingest/batch",
    response_model=BatchIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_logs_batch(
    data: LogBatchCreate,
    api_key: ApiKey = Depends(get_current_api_key),
    db: AsyncSession = Depends(get_db),
) -> BatchIngestResponse:
    """Bulk-ingest a batch of logs in one call (the shape log shippers send)."""
    await _enforce_ingest_limit(api_key, cost=len(data.logs))
    logs = await log_svc.create_logs_batch(db, api_key.tenant_id, data)
    return BatchIngestResponse(ingested=len(logs))
