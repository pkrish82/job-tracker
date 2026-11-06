import uuid

from fastapi import APIRouter, Response, status

from jobtrack.deps import CurrentUser, DbSession, PageParams
from jobtrack.schemas.common import Page
from jobtrack.schemas.tags import TagCreate, TagResponse
from jobtrack.services import tags as service

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("")
def list_tags(user: CurrentUser, db: DbSession, pagination: PageParams) -> Page[TagResponse]:
    items, total = service.list_tags(
        db, user.id, page=pagination.page, page_size=pagination.page_size
    )
    return Page(
        items=[TagResponse.model_validate(t) for t in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_tag(body: TagCreate, user: CurrentUser, db: DbSession) -> TagResponse:
    return TagResponse.model_validate(service.create_tag(db, user.id, body))


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(tag_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    service.delete_tag(db, user.id, tag_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
