import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from jobtrack.models.base import Base
from jobtrack.models.enums import ApplicationStatus, EventKind, text_enum


class Event(Base):
    """One entry in an application's history. No user_id: ownership is via the application."""

    __tablename__ = "events"
    __table_args__ = (
        # Status changes carry both statuses; every other kind carries neither.
        CheckConstraint(
            "(kind = 'status_change' AND from_status IS NOT NULL AND to_status IS NOT NULL)"
            " OR (kind <> 'status_change' AND from_status IS NULL AND to_status IS NULL)",
            name="status_change_fields",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE")
    )
    kind: Mapped[EventKind] = mapped_column(text_enum(EventKind, "event_kind"))
    from_status: Mapped[ApplicationStatus | None] = mapped_column(
        text_enum(ApplicationStatus, "from_status")
    )
    to_status: Mapped[ApplicationStatus | None] = mapped_column(
        text_enum(ApplicationStatus, "to_status")
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


Index(
    "ix_events_application_id_occurred_at",
    Event.application_id,
    Event.occurred_at.desc(),
)
