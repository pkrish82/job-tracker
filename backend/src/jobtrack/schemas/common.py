from typing import Annotated

from pydantic import BaseModel, Field

# For URLs rendered as links: http(s) only, so a stored value can't be a javascript: link.
HttpUrlStr = Annotated[str, Field(max_length=2048, pattern=r"(?i)^https?://\S+$")]


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
