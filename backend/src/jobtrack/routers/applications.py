import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from jobtrack.deps import CurrentUser, DbSession, PageParams
from jobtrack.models import ApplicationStatus
from jobtrack.schemas.applications import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationSort,
    ApplicationUpdate,
)
from jobtrack.schemas.common import Page
from jobtrack.schemas.events import EventCreate, EventResponse, StatusChangeRequest
from jobtrack.services import applications as service
from jobtrack.services import events as events_service

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("")
def list_applications(
    user: CurrentUser,
    db: DbSession,
    pagination: PageParams,
    status_: Annotated[ApplicationStatus | None, Query(alias="status")] = None,
    company_id: uuid.UUID | None = None,
    tag: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    archived: bool = False,
    sort: ApplicationSort | None = None,
) -> Page[ApplicationResponse]:
    filters = service.ApplicationFilters(
        status=status_, company_id=company_id, tag_id=tag, q=q, archived=archived, sort=sort
    )
    items, total = service.list_applications(
        db, user.id, filters, page=pagination.page, page_size=pagination.page_size
    )
    return Page(
        items=[ApplicationResponse.model_validate(a) for a in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_application(
    body: ApplicationCreate, user: CurrentUser, db: DbSession
) -> ApplicationResponse:
    return ApplicationResponse.model_validate(service.create_application(db, user.id, body))


@router.get("/{application_id}")
def get_application(
    application_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> ApplicationResponse:
    return ApplicationResponse.model_validate(service.get_application(db, user.id, application_id))


@router.patch("/{application_id}")
def update_application(
    application_id: uuid.UUID, body: ApplicationUpdate, user: CurrentUser, db: DbSession
) -> ApplicationResponse:
    return ApplicationResponse.model_validate(
        service.update_application(db, user.id, application_id, body)
    )


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    service.delete_application(db, user.id, application_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{application_id}/status")
def change_status(
    application_id: uuid.UUID, body: StatusChangeRequest, user: CurrentUser, db: DbSession
) -> ApplicationResponse:
    return ApplicationResponse.model_validate(
        events_service.change_status(db, user.id, application_id, body)
    )


@router.get("/{application_id}/events")
def list_events(
    application_id: uuid.UUID, user: CurrentUser, db: DbSession, pagination: PageParams
) -> Page[EventResponse]:
    items, total = events_service.list_events(
        db, user.id, application_id, page=pagination.page, page_size=pagination.page_size
    )
    return Page(
        items=[EventResponse.model_validate(e) for e in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/{application_id}/events", status_code=status.HTTP_201_CREATED)
def add_event(
    application_id: uuid.UUID, body: EventCreate, user: CurrentUser, db: DbSession
) -> EventResponse:
    return EventResponse.model_validate(events_service.add_event(db, user.id, application_id, body))
