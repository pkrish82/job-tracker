import uuid
from collections.abc import Iterable

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from jobtrack.models import Tag
from jobtrack.schemas.tags import TagCreate
from jobtrack.services.errors import ConflictError, InvalidInputError, NotFoundError

DUPLICATE_NAME = "You already have a tag with this name"


def _owned(user_id: uuid.UUID) -> Select[tuple[Tag]]:
    """Every tag query starts here, so it is always scoped to the user."""
    return select(Tag).where(Tag.user_id == user_id)


def list_tags(
    db: Session, user_id: uuid.UUID, *, page: int, page_size: int
) -> tuple[list[Tag], int]:
    query = _owned(user_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(func.lower(Tag.name), Tag.id).limit(page_size).offset((page - 1) * page_size)
    ).all()
    return list(items), total


def create_tag(db: Session, user_id: uuid.UUID, data: TagCreate) -> Tag:
    if db.scalar(select(_owned(user_id).where(Tag.name == data.name).exists())):
        raise ConflictError(DUPLICATE_NAME)
    tag = Tag(user_id=user_id, name=data.name)
    db.add(tag)
    try:
        db.commit()
    except IntegrityError as exc:  # lost a race on the (user_id, name) unique constraint
        db.rollback()
        raise ConflictError(DUPLICATE_NAME) from exc
    return tag


def delete_tag(db: Session, user_id: uuid.UUID, tag_id: uuid.UUID) -> None:
    tag = db.scalar(_owned(user_id).where(Tag.id == tag_id))
    if tag is None:
        raise NotFoundError("Tag")
    db.delete(tag)
    db.commit()


def get_owned_tags(db: Session, user_id: uuid.UUID, tag_ids: Iterable[uuid.UUID]) -> list[Tag]:
    """The given tags, all of which must be the user's. Same error if missing or not theirs."""
    wanted = set(tag_ids)
    if not wanted:
        return []
    tags = list(
        db.scalars(_owned(user_id).where(Tag.id.in_(wanted)).order_by(func.lower(Tag.name))).all()
    )
    if len(tags) != len(wanted):
        raise InvalidInputError("Tag not found")
    return tags
