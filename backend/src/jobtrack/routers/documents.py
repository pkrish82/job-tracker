import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile, status
from fastapi.responses import FileResponse

from jobtrack.deps import CurrentUser, DbSession, PageParams
from jobtrack.models import DocumentKind
from jobtrack.schemas.common import Page
from jobtrack.schemas.documents import DocumentResponse
from jobtrack.services import documents as service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_document(
    user: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    kind: Annotated[DocumentKind, Form()],
    application_id: Annotated[uuid.UUID | None, Form()] = None,
) -> DocumentResponse:
    document = service.create_document(
        db,
        user.id,
        source=file.file,
        filename=file.filename,
        kind=kind,
        application_id=application_id,
    )
    return DocumentResponse.model_validate(document)


@router.get("")
def list_documents(
    user: CurrentUser,
    db: DbSession,
    pagination: PageParams,
    application_id: uuid.UUID | None = None,
    kind: DocumentKind | None = None,
) -> Page[DocumentResponse]:
    items, total = service.list_documents(
        db,
        user.id,
        application_id=application_id,
        kind=kind,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return Page(
        items=[DocumentResponse.model_validate(d) for d in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/{document_id}/download", response_class=FileResponse)
def download_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FileResponse:
    path, filename = service.get_download(db, user.id, document_id)
    # Always a download with a generic type, so a browser never renders an uploaded file.
    return FileResponse(
        path,
        filename=filename,
        media_type="application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    service.delete_document(db, user.id, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
