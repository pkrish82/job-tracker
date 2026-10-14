"""Application history. `change_status` is the only code that may set Application.status."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobtrack.models import Application, ApplicationStatus, Event, EventKind
from jobtrack.schemas.events import EventCreate, StatusChangeRequest
from jobtrack.services.applications import get_application
from jobtrack.services.errors import InvalidInputError


def change_status(
    db: Session, user_id: uuid.UUID, application_id: uuid.UUID, data: StatusChangeRequest
) -> Application:
    """Set the status and append a status_change event in one transaction.

    The new status always wins, even if `occurred_at` is backdated before earlier events.
    Moving to `applied` fills in `applied_at` when it is still empty.
    """
    application = get_application(db, user_id, application_id)
    if application.status == data.to_status:
        raise InvalidInputError(f"Application is already {data.to_status.value}")

    occurred_at = data.occurred_at or datetime.now(UTC)
    db.add(
        Event(
            application_id=application.id,
            kind=EventKind.STATUS_CHANGE,
            from_status=application.status,
            to_status=data.to_status,
            occurred_at=occurred_at,
            summary=data.summary,
        )
    )
    application.status = data.to_status
    if data.to_status is ApplicationStatus.APPLIED and application.applied_at is None:
        application.applied_at = occurred_at
    db.commit()
    db.refresh(application)
    return get_application(db, user_id, application.id)


def list_events(
    db: Session, user_id: uuid.UUID, application_id: uuid.UUID, *, page: int, page_size: int
) -> tuple[list[Event], int]:
    # Raises NotFoundError for another user's application, so events are scoped by user.
    application = get_application(db, user_id, application_id)
    query = select(Event).where(Event.application_id == application.id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Event.occurred_at.desc(), Event.created_at.desc(), Event.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return list(items), total


def add_event(
    db: Session, user_id: uuid.UUID, application_id: uuid.UUID, data: EventCreate
) -> Event:
    application = get_application(db, user_id, application_id)
    event = Event(
        application_id=application.id,
        kind=data.kind,
        occurred_at=data.occurred_at or datetime.now(UTC),
        summary=data.summary,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event
