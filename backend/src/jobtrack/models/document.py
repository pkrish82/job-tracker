import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from jobtrack.models.application import Application
from jobtrack.models.base import Base
from jobtrack.models.enums import DocumentKind, text_enum


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Null means a library item. Deleting an application keeps its documents in the library:
    # a database cascade could not remove their files from disk.
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL"), index=True
    )
    kind: Mapped[DocumentKind] = mapped_column(text_enum(DocumentKind, "document_kind"))
    filename: Mapped[str] = mapped_column(String)  # original name, for display only
    storage_path: Mapped[str] = mapped_column(String)  # opaque key, see jobtrack.storage
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application | None] = relationship(lazy="raise")
