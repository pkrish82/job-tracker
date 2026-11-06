import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from jobtrack.models.enums import ApplicationStatus, Source, WorkMode
from jobtrack.schemas.common import HttpUrlStr
from jobtrack.schemas.companies import CompanySummary
from jobtrack.schemas.tags import TagResponse

RoleTitle = Annotated[str, Field(min_length=1, max_length=200)]
ShortText = Annotated[str, Field(max_length=200)]
Salary = Annotated[int, Field(ge=0, le=100_000_000)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class ApplicationSort(StrEnum):
    CREATED_DESC = "-created_at"
    CREATED_ASC = "created_at"
    UPDATED_DESC = "-updated_at"
    UPDATED_ASC = "updated_at"
    APPLIED_DESC = "-applied_at"
    APPLIED_ASC = "applied_at"
    ROLE_ASC = "role_title"
    ROLE_DESC = "-role_title"
    RELEVANCE = "relevance"


class _ApplicationFields(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("currency", mode="before", check_fields=False)
    @classmethod
    def upper_currency(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("applied_at", mode="after", check_fields=False)
    @classmethod
    def to_utc(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None

    @model_validator(mode="after")
    def salary_range(self) -> Self:
        low = getattr(self, "salary_min", None)
        high = getattr(self, "salary_max", None)
        if low is not None and high is not None and low > high:
            raise ValueError("salary_min must not exceed salary_max")
        return self


class ApplicationCreate(_ApplicationFields):
    # No status: new applications start as "saved"; changes go through the status endpoint.
    company_id: uuid.UUID
    role_title: RoleTitle
    location: ShortText | None = None
    work_mode: WorkMode | None = None
    source: Source | None = None
    job_url: HttpUrlStr | None = None
    salary_min: Salary | None = None
    salary_max: Salary | None = None
    currency: Currency | None = None
    applied_at: AwareDatetime | None = None
    tag_ids: list[uuid.UUID] = Field(default_factory=list)


class ApplicationUpdate(_ApplicationFields):
    """PATCH body: only the fields that are sent are changed. Status is not editable here."""

    company_id: uuid.UUID | None = None
    role_title: RoleTitle | None = None
    location: ShortText | None = None
    work_mode: WorkMode | None = None
    source: Source | None = None
    job_url: HttpUrlStr | None = None
    salary_min: Salary | None = None
    salary_max: Salary | None = None
    currency: Currency | None = None
    applied_at: AwareDatetime | None = None
    archived: bool | None = None
    tag_ids: list[uuid.UUID] | None = None  # replaces the whole set of tags

    @model_validator(mode="after")
    def required_fields_not_null(self) -> Self:
        for field in ("company_id", "role_title", "archived", "tag_ids"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company: CompanySummary
    tags: list[TagResponse]
    role_title: str
    location: str | None
    work_mode: WorkMode | None
    source: Source | None
    job_url: str | None
    salary_min: int | None
    salary_max: int | None
    currency: str | None
    status: ApplicationStatus
    applied_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
