"""Tiny in-process daily scheduler for the retention sweep.

Avoids an extra dependency (celery/cron) for a single periodic job. Runs the retention
purge once per day at ``RETENTION_SWEEP_HOUR_UTC``. For multi-replica deployments use an
external scheduler instead so the job runs once cluster-wide.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import session_scope
from app.recognition.engine import engine
from app.services.retention import purge_expired

log = get_logger("crs.scheduler")


def _seconds_until_next_run() -> float:
    now = datetime.now(UTC)
    target = now.replace(
        hour=settings.retention_sweep_hour_utc, minute=0, second=0, microsecond=0
    )
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def retention_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=_seconds_until_next_run())
            return  # stop requested
        except TimeoutError:
            pass  # time to run
        try:
            # purge_expired is synchronous DB work; run it off the event loop.
            purged = await asyncio.to_thread(_run_purge)
            log.info("scheduled_retention_done", purged=purged)
        except Exception as exc:  # noqa: BLE001
            log.error("scheduled_retention_failed", error=str(exc))


def _run_purge() -> int:
    with session_scope() as db:
        count = purge_expired(db)
        engine.reload(db)
        return count
