import uuid
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from jobtrack.models.enums import ApplicationStatus, EventKind

Summary = Annotated[str, Field(min_length=1, max_length=10_000)]


class _EventInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("occurred_at", mode="after", check_fields=False)
    @classmethod
    def to_utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None


class StatusChangeRequest(_EventInput):
    to_status: ApplicationStatus
    occurred_at: AwareDatetime | None = None  # defaults to now
    summary: Summary | None = None


class EventCreate(_EventInput):
    """A manual timeline entry. Status changes go through the status endpoint instead."""

    kind: EventKind
    occurred_at: AwareDatetime | None = None  # defaults to now
    summary: Summary

    @field_validator("kind")
    @classmethod
    def not_status_change(cls, value: EventKind) -> EventKind:
        if value is EventKind.STATUS_CHANGE:
            raise ValueError("use POST /applications/{id}/status to change status")
        return value


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    kind: EventKind
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus | None
    occurred_at: datetime
    summary: str | None
    created_at: datetime
