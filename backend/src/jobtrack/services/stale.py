"""The one definition of a stale application, shared by the stats page and the reminder job.

Stale: an open (not closed, not archived) application whose last activity — the later of
created_at and its newest event — is more than STALE_AFTER_DAYS ago. These conditions are
not scoped to a user; callers that act for one user must add that filter.
"""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, select

from jobtrack.models import Application, ApplicationStatus, Event

CLOSED_STATUSES = (
    ApplicationStatus.REJECTED,
    ApplicationStatus.WITHDRAWN,
    ApplicationStatus.GHOSTED,
)
STALE_AFTER_DAYS = 14


def last_activity() -> ColumnElement[Any]:
    latest_event = (
        select(func.max(Event.occurred_at))
        .where(Event.application_id == Application.id)
        # Explicit: this is also used nested more than one query deep.
        .correlate(Application)
        .scalar_subquery()
    )
    return func.greatest(Application.created_at, latest_event)  # NULLs are ignored


def stale_conditions(now: datetime) -> list[ColumnElement[bool]]:
    return [
        Application.archived_at.is_(None),
        Application.status.not_in(CLOSED_STATUSES),
        last_activity() < now - timedelta(days=STALE_AFTER_DAYS),
    ]
