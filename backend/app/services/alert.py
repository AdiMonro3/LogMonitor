"""Alert logic: creating alerts for anomalies and tracking delivery state.

Actual delivery (Slack/email/webhook) is a stub here (:func:`dispatch_alert`);
a future worker polls for ``PENDING`` rows and performs real I/O, then calls the
``mark_alert_*`` helpers to record the outcome. Alerts have no ``tenant_id`` of
their own — the tenant is reached transitively through the owning anomaly.
"""

from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.model.alert import Alert, AlertChannel, AlertStatus
from app.model.anomaly import Anomaly
from app.model.base import utcnow
from app.schemas.alert import AlertCreate
from app.services.exceptions import NotFoundError


async def create_alert(db: AsyncSession, data: AlertCreate) -> Alert:
    """Queue an alert for an anomaly (status ``PENDING``).

    Raises ``NotFoundError`` if the referenced anomaly doesn't exist.
    """
    anomaly = await db.get(Anomaly, data.anomaly_id)
    if anomaly is None:
        raise NotFoundError(f"anomaly {data.anomaly_id} not found")

    alert = Alert(
        anomaly_id=data.anomaly_id,
        channel=data.channel,
        target=data.target,
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    return alert


async def list_alerts(
    db: AsyncSession,
    tenant_id: int,
    *,
    status: Optional[AlertStatus] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Alert]:
    """List a tenant's alerts (joined through Anomaly), newest first.

    Optional ``status`` filter uses the indexed ``alerts.status`` column.
    """
    stmt = (
        select(Alert)
        .join(Anomaly, Alert.anomaly_id == Anomaly.id)
        .where(Anomaly.tenant_id == tenant_id)
    )
    if status is not None:
        stmt = stmt.where(Alert.status == status)

    stmt = stmt.order_by(Alert.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def mark_alert_sent(db: AsyncSession, alert_id: int) -> Alert:
    """Mark an alert delivered: status ``SENT``, stamp ``sent_at``, clear error."""
    alert = await _get_alert(db, alert_id)
    alert.status = AlertStatus.SENT
    alert.sent_at = utcnow()
    alert.error = None
    await db.commit()
    await db.refresh(alert)
    return alert


async def mark_alert_failed(db: AsyncSession, alert_id: int, error: str) -> Alert:
    """Mark an alert failed: status ``FAILED`` and record the provider error."""
    alert = await _get_alert(db, alert_id)
    alert.status = AlertStatus.FAILED
    alert.error = error
    await db.commit()
    await db.refresh(alert)
    return alert


def _looks_like_url(target: str) -> bool:
    return target.startswith("http://") or target.startswith("https://")


def _format_slack_message(anomaly: Optional[Anomaly]) -> dict:
    if anomaly is None:
        return {"text": "LogMonitor anomaly detected."}
    return {
        "text": (
            f":rotating_light: *{anomaly.severity.value} anomaly* in "
            f"`{anomaly.service}` (confidence {anomaly.confidence:.0%})\n{anomaly.summary}"
        )
    }


async def dispatch_alert(db: AsyncSession, alert: Alert) -> Alert:
    """Deliver an alert to its channel and record the outcome.

    Currently implements the Slack/webhook channel via an HTTP POST. The webhook
    URL is the alert's ``target`` if it's a URL, else the configured
    ``SLACK_WEBHOOK_URL``. With no destination available the alert is left
    ``PENDING`` (nothing to send to). Success -> ``SENT``, failure -> ``FAILED``.
    """
    webhook = alert.target if _looks_like_url(alert.target) else settings.SLACK_WEBHOOK_URL
    if alert.channel != AlertChannel.SLACK or not webhook:
        return alert  # unsupported channel or no destination configured

    anomaly = await db.get(Anomaly, alert.anomaly_id)
    payload = _format_slack_message(anomaly)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(webhook, json=payload)
            resp.raise_for_status()
    except Exception as exc:  # network error or non-2xx — record for retry/debugging
        return await mark_alert_failed(db, alert.id, str(exc))
    return await mark_alert_sent(db, alert.id)


async def _get_alert(db: AsyncSession, alert_id: int) -> Alert:
    alert = await db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError(f"alert {alert_id} not found")
    return alert
