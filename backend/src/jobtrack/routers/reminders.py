import uuid

from fastapi import APIRouter, Response, status
from pydantic import AwareDatetime

from jobtrack.deps import CurrentUser, DbSession, PageParams
from jobtrack.schemas.common import Page
from jobtrack.schemas.reminders import ReminderCreate, ReminderResponse
from jobtrack.services import reminders as service

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("")
def list_reminders(
    user: CurrentUser,
    db: DbSession,
    pagination: PageParams,
    due_before: AwareDatetime | None = None,
    include_completed: bool = False,
) -> Page[ReminderResponse]:
    items, total = service.list_reminders(
        db,
        user.id,
        due_before=due_before,
        include_completed=include_completed,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return Page(
        items=[ReminderResponse.model_validate(r) for r in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_reminder(body: ReminderCreate, user: CurrentUser, db: DbSession) -> ReminderResponse:
    return ReminderResponse.model_validate(service.create_reminder(db, user.id, body))


@router.post("/{reminder_id}/complete")
def complete_reminder(reminder_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ReminderResponse:
    return ReminderResponse.model_validate(service.complete_reminder(db, user.id, reminder_id))


@router.delete("/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reminder(reminder_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    service.delete_reminder(db, user.id, reminder_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
