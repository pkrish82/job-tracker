import unicodedata
import uuid
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from jobtrack import storage
from jobtrack.config import get_settings
from jobtrack.models import Document, DocumentKind
from jobtrack.services.applications import get_application
from jobtrack.services.errors import InvalidInputError, NotFoundError, PayloadTooLargeError

ALLOWED_EXTENSIONS = frozenset(
    {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".png", ".jpg", ".jpeg"}
)
MAX_FILENAME_LENGTH = 255


def clean_filename(raw: str | None) -> str:
    """A display name from the client's filename: no directories or control characters."""
    name = PurePosixPath((raw or "").replace("\\", "/")).name
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C").strip()
    if name in {".", ".."}:
        return ""
    if len(name) > MAX_FILENAME_LENGTH:
        suffix = PurePosixPath(name).suffix[:16]
        name = name[: MAX_FILENAME_LENGTH - len(suffix)] + suffix
    return name


def _check_type(filename: str) -> None:
    if not filename:
        raise InvalidInputError("File needs a name")
    if PurePosixPath(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ext.lstrip(".") for ext in ALLOWED_EXTENSIONS))
        raise InvalidInputError(f"File type not allowed. Use one of: {allowed}")


def _owned(user_id: uuid.UUID) -> Select[tuple[Document]]:
    """Every document query starts here, so it is always scoped to the user."""
    return (
        select(Document)
        .where(Document.user_id == user_id)
        .options(joinedload(Document.application))
    )


def create_document(
    db: Session,
    user_id: uuid.UUID,
    *,
    source: BinaryIO,
    filename: str | None,
    kind: DocumentKind,
    application_id: uuid.UUID | None,
) -> Document:
    name = clean_filename(filename)
    _check_type(name)
    if application_id is not None:
        try:
            get_application(db, user_id, application_id)
        except NotFoundError:
            raise InvalidInputError("Application not found") from None

    try:
        key = storage.save(source)
    except storage.FileTooLargeError:
        limit_mb = get_settings().max_upload_bytes // (1024 * 1024)
        raise PayloadTooLargeError(f"File is larger than the {limit_mb} MB limit") from None
    except storage.EmptyFileError:
        raise InvalidInputError("File is empty") from None

    document = Document(
        user_id=user_id,
        application_id=application_id,
        kind=kind,
        filename=name,
        storage_path=key,
    )
    db.add(document)
    try:
        db.commit()
    except BaseException:
        db.rollback()
        storage.delete(key)  # no row points at this file
        raise
    return get_document(db, user_id, document.id)


def list_documents(
    db: Session,
    user_id: uuid.UUID,
    *,
    application_id: uuid.UUID | None,
    kind: DocumentKind | None,
    page: int,
    page_size: int,
) -> tuple[list[Document], int]:
    query = _owned(user_id)
    if application_id is not None:
        query = query.where(Document.application_id == application_id)
    if kind is not None:
        query = query.where(Document.kind == kind)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(Document.created_at.desc(), Document.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return list(items), total


def get_document(db: Session, user_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    document = db.scalar(_owned(user_id).where(Document.id == document_id))
    if document is None:
        raise NotFoundError("Document")
    return document


def get_download(db: Session, user_id: uuid.UUID, document_id: uuid.UUID) -> tuple[Path, str]:
    """The file's path and display name, after checking that the user owns it."""
    document = get_document(db, user_id, document_id)
    path = storage.path_for(document.storage_path)
    if not path.is_file():
        raise NotFoundError("Document file")
    return path, document.filename


def delete_document(db: Session, user_id: uuid.UUID, document_id: uuid.UUID) -> None:
    document = get_document(db, user_id, document_id)
    key = document.storage_path
    db.delete(document)
    db.commit()
    # After the commit: at worst a failure here leaves an unreachable file, never a dead row.
    storage.delete(key)
