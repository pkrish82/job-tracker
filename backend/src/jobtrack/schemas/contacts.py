import uuid
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from jobtrack.schemas.common import HttpUrlStr
from jobtrack.schemas.companies import CompanySummary

Name = Annotated[str, Field(min_length=1, max_length=200)]
Title = Annotated[str, Field(max_length=200)]
Notes = Annotated[str, Field(max_length=10_000)]


class ContactCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: Name
    company_id: uuid.UUID | None = None
    title: Title | None = None
    email: EmailStr | None = None
    linkedin_url: HttpUrlStr | None = None
    notes: Notes | None = None


class ContactUpdate(BaseModel):
    """PATCH body: only the fields that are sent are changed."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: Name | None = None
    company_id: uuid.UUID | None = None
    title: Title | None = None
    email: EmailStr | None = None
    linkedin_url: HttpUrlStr | None = None
    notes: Notes | None = None

    @model_validator(mode="after")
    def name_not_null(self) -> Self:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class ContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    company: CompanySummary | None
    title: str | None
    email: str | None
    linkedin_url: str | None
    notes: str | None
