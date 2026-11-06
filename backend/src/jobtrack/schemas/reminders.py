import uuid
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from jobtrack.schemas.common import ApplicationRef


class ReminderCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    message: Annotated[str, Field(min_length=1, max_length=2000)]
    due_at: AwareDatetime
    application_id: uuid.UUID | None = None

    @field_validator("due_at", mode="after")
    @classmethod
    def to_utc(cls, value: datetime) -> datetime:
        return value.astimezone(UTC)


class ReminderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application: ApplicationRef | None
    due_at: datetime
    message: str
    completed_at: datetime | None
    auto: bool
    created_at: datetime
