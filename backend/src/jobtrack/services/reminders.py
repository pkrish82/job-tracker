import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload

from jobtrack.models import Application, Company, Reminder
from jobtrack.schemas.reminders import ReminderCreate
from jobtrack.services.applications import get_application
from jobtrack.services.errors import InvalidInputError, NotFoundError
from jobtrack.services.stale import STALE_AFTER_DAYS, last_activity, stale_conditions


def _owned(user_id: uuid.UUID) -> Select[tuple[Reminder]]:
    """Every per-user reminder query starts here, so it is always scoped to the user."""
    return (
        select(Reminder)
        .where(Reminder.user_id == user_id)
        .options(joinedload(Reminder.application))
    )


def list_reminders(
    db: Session,
    user_id: uuid.UUID,
    *,
    due_before: datetime | None,
    include_completed: bool,
    page: int,
    page_size: int,
) -> tuple[list[Reminder], int]:
    query = _owned(user_id)
    if due_before is not None:
        query = query.where(Reminder.due_at < due_before)
    if not include_completed:
        query = query.where(Reminder.completed_at.is_(None))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Reminder.due_at, Reminder.id).limit(page_size).offset((page - 1) * page_size)
    ).all()
    return list(items), total


def _get_reminder(db: Session, user_id: uuid.UUID, reminder_id: uuid.UUID) -> Reminder:
    reminder = db.scalar(_owned(user_id).where(Reminder.id == reminder_id))
    if reminder is None:
        raise NotFoundError("Reminder")
    return reminder


def create_reminder(db: Session, user_id: uuid.UUID, data: ReminderCreate) -> Reminder:
    if data.application_id is not None:
        try:
            get_application(db, user_id, data.application_id)
        except NotFoundError:
            raise InvalidInputError("Application not found") from None
    reminder = Reminder(user_id=user_id, **data.model_dump())
    db.add(reminder)
    db.commit()
    return _get_reminder(db, user_id, reminder.id)


def complete_reminder(db: Session, user_id: uuid.UUID, reminder_id: uuid.UUID) -> Reminder:
    """Mark it done. Completing one that is already done keeps the original time."""
    reminder = _get_reminder(db, user_id, reminder_id)
    if reminder.completed_at is None:
        reminder.completed_at = datetime.now(UTC)
        db.commit()
    return reminder


def delete_reminder(db: Session, user_id: uuid.UUID, reminder_id: uuid.UUID) -> None:
    db.delete(_get_reminder(db, user_id, reminder_id))
    db.commit()


def sync_stale_reminders(db: Session, now: datetime | None = None) -> tuple[int, int]:
    """The scheduled job: returns (reminders created, reminders closed). Safe to rerun.

    This works across all users, so it is the one reminder query not scoped by user_id. Each
    reminder takes its user_id from the application it is about.

    - Open automatic reminders close once their application is no longer stale.
    - A stale application gets one reminder per quiet spell: none if an automatic reminder
      was already created since its last activity, even if the user has completed it.
    """
    now = now or datetime.now(UTC)
    stale_ids = select(Application.id).where(*stale_conditions(now))
    closed = db.scalars(
        update(Reminder)
        .where(
            Reminder.auto.is_(True),
            Reminder.completed_at.is_(None),
            Reminder.application_id.not_in(stale_ids),
        )
        .values(completed_at=now)
        .returning(Reminder.id)
    ).all()

    already_reminded = (
        select(Reminder.id)
        .where(
            Reminder.application_id == Application.id,
            Reminder.auto.is_(True),
            Reminder.created_at >= last_activity(),
        )
        .correlate(Application)
        .exists()
    )
    rows = db.execute(
        select(Application.id, Application.user_id, Application.role_title, Company.name)
        .join(Company, Company.id == Application.company_id)
        .where(*stale_conditions(now), ~already_reminded)
    ).all()
    created = 0
    if rows:
        values: list[dict[str, Any]] = [
            {
                "id": uuid.uuid4(),
                "user_id": user_id,
                "application_id": application_id,
                "due_at": now,
                "message": (
                    f"No activity on {role_title} at {company} for {STALE_AFTER_DAYS}+ days. "
                    "Time to follow up?"
                ),
                "auto": True,
                "created_at": now,
            }
            for application_id, user_id, role_title, company in rows
        ]
        inserted = db.scalars(
            # An overlapping run may have got there first; the unique index decides.
            insert(Reminder)
            .values(values)
            .on_conflict_do_nothing(
                index_elements=["application_id"],
                index_where=text("auto AND completed_at IS NULL"),
            )
            .returning(Reminder.id)
        ).all()
        created = len(inserted)
    db.commit()
    return created, len(closed)
