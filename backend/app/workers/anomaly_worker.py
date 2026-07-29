"""Background anomaly scan: the job APScheduler runs every ~60s.

For each tenant it pulls the last few minutes of logs, runs LLM anomaly
detection, and for each confirmed anomaly creates and dispatches a Slack alert —
deduplicated per (tenant, service) via Redis so the same issue doesn't page
twice inside the dedup window.
"""

import logging
from datetime import timedelta

from app.core.config import settings
from app.core.redis import get_redis
from app.db.connectdb import async_session
from app.model.alert import AlertChannel
from app.model.base import utcnow
from app.schemas.alert import AlertCreate
from app.services import alert as alert_svc
from app.services import anomaly as anomaly_svc
from app.services import log as log_svc
from app.services import tenant as tenant_svc

logger = logging.getLogger(__name__)

# How far back each scan looks. A small multiple of the scan interval so brief
# overlaps don't miss logs that landed between runs.
_LOOKBACK = timedelta(seconds=max(300, settings.ANOMALY_SCAN_INTERVAL_SECONDS * 5))


async def _should_alert(tenant_id: int, service: str) -> bool:
    """Redis-backed dedup: True the first time a (tenant, service) fires within
    the window; False (suppressed) for repeats. Always True if Redis is absent."""
    redis = get_redis()
    if redis is None:
        return True
    key = f"alertdedup:{tenant_id}:{service}"
    was_set = await redis.set(key, "1", nx=True, ex=settings.ALERT_DEDUP_WINDOW_SECONDS)
    return bool(was_set)


async def scan_tenant(tenant_id: int) -> None:
    """Detect anomalies for one tenant and dispatch (deduped) alerts."""
    async with async_session() as db:
        since = utcnow() - _LOOKBACK
        logs = await log_svc.list_logs(db, tenant_id, start=since, limit=1000)
        if not logs:
            return
        anomalies = await anomaly_svc.detect_anomalies(db, tenant_id, logs)
        for anomaly in anomalies:
            service = anomaly.service
            if not await _should_alert(tenant_id, service):
                continue
            alert = await alert_svc.create_alert(
                db,
                AlertCreate(
                    anomaly_id=anomaly.id,
                    channel=AlertChannel.SLACK,
                    target=settings.SLACK_WEBHOOK_URL or "#alerts",
                ),
            )
            await alert_svc.dispatch_alert(db, alert)


async def scan_all_tenants() -> None:
    """Scan every tenant. Errors in one tenant don't abort the rest."""
    async with async_session() as db:
        tenants = await tenant_svc.list_tenants(db, limit=1000)
    for tenant in tenants:
        try:
            await scan_tenant(tenant.id)
        except Exception:  # noqa: BLE001 - one bad tenant shouldn't stop the sweep
            logger.exception("anomaly scan failed for tenant %s", tenant.id)
