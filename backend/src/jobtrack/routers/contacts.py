import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from jobtrack.deps import CurrentUser, DbSession, PageParams
from jobtrack.schemas.common import Page
from jobtrack.schemas.contacts import ContactCreate, ContactResponse, ContactUpdate
from jobtrack.services import contacts as service

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("")
def list_contacts(
    user: CurrentUser,
    db: DbSession,
    pagination: PageParams,
    company_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> Page[ContactResponse]:
    items, total = service.list_contacts(
        db,
        user.id,
        company_id=company_id,
        q=q,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return Page(
        items=[ContactResponse.model_validate(c) for c in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_contact(body: ContactCreate, user: CurrentUser, db: DbSession) -> ContactResponse:
    return ContactResponse.model_validate(service.create_contact(db, user.id, body))


@router.patch("/{contact_id}")
def update_contact(
    contact_id: uuid.UUID, body: ContactUpdate, user: CurrentUser, db: DbSession
) -> ContactResponse:
    return ContactResponse.model_validate(service.update_contact(db, user.id, contact_id, body))


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(contact_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    service.delete_contact(db, user.id, contact_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
