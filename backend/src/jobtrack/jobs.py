"""Background jobs, run by a scheduler inside the API process."""

import logging
from datetime import UTC, datetime

from apscheduler.schedulers.background import BackgroundScheduler

from jobtrack.db import SessionLocal
from jobtrack.services.reminders import sync_stale_reminders

logger = logging.getLogger(__name__)


def run_stale_reminders() -> None:
    with SessionLocal() as db:
        created, closed = sync_stale_reminders(db)
    logger.info("Stale reminders: %d created, %d closed", created, closed)


def build_scheduler() -> BackgroundScheduler:
    """Daily, and once at startup so a server that restarts often still runs the job."""
    scheduler = BackgroundScheduler(timezone=UTC)
    scheduler.add_job(
        run_stale_reminders,
        "interval",
        hours=24,
        id="stale_reminders",
        next_run_time=datetime.now(UTC),
        coalesce=True,
        max_instances=1,
    )
    return scheduler
