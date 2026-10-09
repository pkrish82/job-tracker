import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from jobtrack.deps import CurrentUser, DbSession, PageParams
from jobtrack.schemas.common import Page
from jobtrack.schemas.companies import CompanyCreate, CompanyResponse, CompanyUpdate
from jobtrack.services import companies as service

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("")
def list_companies(
    user: CurrentUser,
    db: DbSession,
    pagination: PageParams,
    q: Annotated[str | None, Query(max_length=200)] = None,
) -> Page[CompanyResponse]:
    items, total = service.list_companies(
        db, user.id, q=q, page=pagination.page, page_size=pagination.page_size
    )
    return Page(
        items=[CompanyResponse.model_validate(c) for c in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_company(body: CompanyCreate, user: CurrentUser, db: DbSession) -> CompanyResponse:
    return CompanyResponse.model_validate(service.create_company(db, user.id, body))


@router.patch("/{company_id}")
def update_company(
    company_id: uuid.UUID, body: CompanyUpdate, user: CurrentUser, db: DbSession
) -> CompanyResponse:
    return CompanyResponse.model_validate(service.update_company(db, user.id, company_id, body))


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_company(company_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    service.delete_company(db, user.id, company_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
