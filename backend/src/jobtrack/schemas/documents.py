import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from jobtrack.models.enums import DocumentKind


class DocumentApplication(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role_title: str


class DocumentResponse(BaseModel):
    """Never includes storage_path: the key stays on the server."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application: DocumentApplication | None
    kind: DocumentKind
    filename: str
    created_at: datetime
