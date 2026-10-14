"""Dashboard numbers. Every query is scoped to the user through applications.user_id.

Definitions (also in docs/schema.md):
- Funnel: current status of every application, archived ones included.
- Response: the first status_change into a RESPONSE_STATUSES value at or after
  applied_at. Moves to ghosted or withdrawn are not responses.
- Stale: an open (not closed, not archived) application whose last activity — the later
  of created_at and its newest event — is more than STALE_AFTER_DAYS ago.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import Float, cast, extract, func, select, true
from sqlalchemy.orm import Session

from jobtrack.models import Application, ApplicationStatus, Event, EventKind
from jobtrack.schemas.stats import StatsResponse, StatusCount

RESPONSE_STATUSES = (
    ApplicationStatus.SCREENING,
    ApplicationStatus.INTERVIEWING,
    ApplicationStatus.OFFER,
    ApplicationStatus.REJECTED,
)
CLOSED_STATUSES = (
    ApplicationStatus.REJECTED,
    ApplicationStatus.WITHDRAWN,
    ApplicationStatus.GHOSTED,
)
STALE_AFTER_DAYS = 14
SECONDS_PER_DAY = 86_400.0


def get_stats(db: Session, user_id: uuid.UUID, now: datetime | None = None) -> StatsResponse:
    now = now or datetime.now(UTC)
    funnel = _funnel(db, user_id)
    applied, responded, median_days = _responses(db, user_id)
    return StatsResponse(
        funnel=funnel,
        total=sum(row.count for row in funnel),
        applied=applied,
        responded=responded,
        response_rate=round(responded / applied, 4) if applied else None,
        median_days_to_first_response=(round(median_days, 1) if median_days is not None else None),
        stale=_stale(db, user_id, now),
        stale_after_days=STALE_AFTER_DAYS,
    )


def _funnel(db: Session, user_id: uuid.UUID) -> list[StatusCount]:
    counts = dict(
        db.execute(
            select(Application.status, func.count())
            .where(Application.user_id == user_id)
            .group_by(Application.status)
        )
        .tuples()
        .all()
    )
    return [StatusCount(status=s, count=counts.get(s, 0)) for s in ApplicationStatus]


def _responses(db: Session, user_id: uuid.UUID) -> tuple[int, int, float | None]:
    """(applied count, responded count, median days from applied_at to first response)."""
    # For each application, its earliest qualifying response event (LATERAL ... LIMIT 1).
    first_response = (
        select(Event.occurred_at.label("responded_at"))
        .where(
            Event.application_id == Application.id,
            Event.kind == EventKind.STATUS_CHANGE,
            Event.to_status.in_(RESPONSE_STATUSES),
            Event.occurred_at >= Application.applied_at,
        )
        .order_by(Event.occurred_at)
        .limit(1)
        .lateral("first_response")
    )
    days_to_response = (
        cast(extract("epoch", first_response.c.responded_at - Application.applied_at), Float)
        / SECONDS_PER_DAY
    )
    applied, responded, median_days = db.execute(
        select(
            func.count(),
            func.count(first_response.c.responded_at),
            func.percentile_cont(0.5).within_group(days_to_response),
        )
        .select_from(Application)
        .outerjoin(first_response, true())
        .where(Application.user_id == user_id, Application.applied_at.is_not(None))
    ).one()
    return applied, responded, median_days


def _stale(db: Session, user_id: uuid.UUID, now: datetime) -> int:
    latest_event = (
        select(func.max(Event.occurred_at))
        .where(Event.application_id == Application.id)
        .scalar_subquery()
    )
    last_activity = func.greatest(Application.created_at, latest_event)  # NULLs are ignored
    cutoff = now - timedelta(days=STALE_AFTER_DAYS)
    return (
        db.scalar(
            select(func.count())
            .select_from(Application)
            .where(
                Application.user_id == user_id,
                Application.archived_at.is_(None),
                Application.status.not_in(CLOSED_STATUSES),
                last_activity < cutoff,
            )
        )
        or 0
    )
