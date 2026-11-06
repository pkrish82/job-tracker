import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

# For URLs rendered as links: http(s) only, so a stored value can't be a javascript: link.
HttpUrlStr = Annotated[str, Field(max_length=2048, pattern=r"(?i)^https?://\S+$")]


class ApplicationRef(BaseModel):
    """How documents and reminders refer to an application."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role_title: str


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
