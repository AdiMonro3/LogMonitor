"""APScheduler wiring for the periodic anomaly scan.

Started/stopped from the FastAPI lifespan. The scan only runs when AI is
configured (an ANTHROPIC_API_KEY is set) — without it, detection is a no-op, so
there's nothing to schedule.
"""

import logging
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings
from app.workers.anomaly_worker import scan_all_tenants

logger = logging.getLogger(__name__)

_scheduler: Optional[AsyncIOScheduler] = None


def start_scheduler() -> None:
    """Start the 60s anomaly-scan job (no-op if AI isn't configured)."""
    global _scheduler
    if not settings.ANTHROPIC_API_KEY:
        logger.info("ANTHROPIC_API_KEY not set — anomaly scan scheduler disabled")
        return
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        scan_all_tenants,
        trigger="interval",
        seconds=settings.ANOMALY_SCAN_INTERVAL_SECONDS,
        id="anomaly-scan",
        max_instances=1,   # don't overlap runs
        coalesce=True,      # collapse missed runs into one
    )
    _scheduler.start()
    logger.info(
        "anomaly scan scheduler started (every %ss)", settings.ANOMALY_SCAN_INTERVAL_SECONDS
    )


def stop_scheduler() -> None:
    """Stop the scheduler on shutdown."""
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
