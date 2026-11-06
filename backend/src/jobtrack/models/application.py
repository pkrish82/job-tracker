import uuid
from datetime import datetime

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from jobtrack.models.base import Base
from jobtrack.models.company import Company
from jobtrack.models.enums import ApplicationStatus, Source, WorkMode, text_enum
from jobtrack.models.tag import Tag, application_tags


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(
            "salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max",
            name="salary_range",
        ),
        Index("ix_applications_user_id_status", "user_id", "status"),
        Index("ix_applications_search_vector", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"), index=True
    )
    role_title: Mapped[str] = mapped_column(String)
    location: Mapped[str | None] = mapped_column(String)
    work_mode: Mapped[WorkMode | None] = mapped_column(text_enum(WorkMode, "work_mode"))
    source: Mapped[Source | None] = mapped_column(text_enum(Source, "source"))
    job_url: Mapped[str | None] = mapped_column(String)
    salary_min: Mapped[int | None]
    salary_max: Mapped[int | None]
    currency: Mapped[str | None] = mapped_column(CHAR(3))  # ISO 4217
    # Changed only through the status service function (step 4), never assigned directly.
    status: Mapped[ApplicationStatus] = mapped_column(
        text_enum(ApplicationStatus, "status"),
        default=ApplicationStatus.SAVED,
        server_default=ApplicationStatus.SAVED.value,
    )
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # Maintained only by database triggers (see the full-text search migration): role title,
    # company name and notes, and timeline summaries. Never set or loaded by the app.
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR, server_default=FetchedValue(), server_onupdate=FetchedValue(), deferred=True
    )

    company: Mapped[Company] = relationship(lazy="raise")
    tags: Mapped[list[Tag]] = relationship(
        secondary=application_tags, order_by=lambda: func.lower(Tag.name), lazy="raise"
    )


Index(
    "ix_applications_user_id_created_at",
    Application.user_id,
    Application.created_at.desc(),
)
