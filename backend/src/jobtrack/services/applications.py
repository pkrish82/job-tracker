import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    ColumnElement,
    Select,
    UnaryExpression,
    false,
    func,
    literal_column,
    select,
)
from sqlalchemy.orm import Session, joinedload, selectinload

from jobtrack.models import Application, ApplicationStatus, application_tags
from jobtrack.schemas.applications import ApplicationCreate, ApplicationSort, ApplicationUpdate
from jobtrack.services.companies import get_company
from jobtrack.services.errors import InvalidInputError, NotFoundError
from jobtrack.services.search import prefix_tsquery
from jobtrack.services.tags import get_owned_tags

# Must match the configuration the search_vector triggers use.
SEARCH_CONFIG: ColumnElement[Any] = literal_column("'english'::regconfig")

SORT_ORDER: dict[ApplicationSort, UnaryExpression[Any]] = {
    ApplicationSort.CREATED_DESC: Application.created_at.desc(),
    ApplicationSort.CREATED_ASC: Application.created_at.asc(),
    ApplicationSort.UPDATED_DESC: Application.updated_at.desc(),
    ApplicationSort.UPDATED_ASC: Application.updated_at.asc(),
    ApplicationSort.APPLIED_DESC: Application.applied_at.desc().nulls_last(),
    ApplicationSort.APPLIED_ASC: Application.applied_at.asc().nulls_last(),
    ApplicationSort.ROLE_ASC: func.lower(Application.role_title).asc(),
    ApplicationSort.ROLE_DESC: func.lower(Application.role_title).desc(),
}


@dataclass(frozen=True)
class ApplicationFilters:
    status: ApplicationStatus | None = None
    company_id: uuid.UUID | None = None
    tag_id: uuid.UUID | None = None
    q: str | None = None
    archived: bool = False
    sort: ApplicationSort | None = None  # best match when searching, otherwise newest first


def _owned(user_id: uuid.UUID) -> Select[tuple[Application]]:
    """Every application query starts here, so it is always scoped to the user."""
    return select(Application).where(Application.user_id == user_id)


def _with_relations(query: Select[tuple[Application]]) -> Select[tuple[Application]]:
    """Eager-load what ApplicationResponse embeds; both relationships are lazy="raise"."""
    return query.options(joinedload(Application.company), selectinload(Application.tags))


def _filtered(user_id: uuid.UUID, filters: ApplicationFilters) -> Select[tuple[Application]]:
    query = _owned(user_id)
    archived: ColumnElement[bool] = (
        Application.archived_at.is_not(None)
        if filters.archived
        else Application.archived_at.is_(None)
    )
    query = query.where(archived)
    if filters.status is not None:
        query = query.where(Application.status == filters.status)
    if filters.company_id is not None:
        query = query.where(Application.company_id == filters.company_id)
    if filters.tag_id is not None:
        query = query.where(
            Application.id.in_(
                select(application_tags.c.application_id).where(
                    application_tags.c.tag_id == filters.tag_id
                )
            )
        )
    if filters.q and filters.q.strip():
        tsquery = _tsquery(filters.q)
        # Text with no words at all (e.g. "!!!") matches nothing.
        query = query.where(
            Application.search_vector.op("@@")(tsquery) if tsquery is not None else false()
        )
    return query


def _tsquery(q: str | None) -> ColumnElement[Any] | None:
    terms = prefix_tsquery(q) if q else None
    return func.to_tsquery(SEARCH_CONFIG, terms) if terms else None


def _order_by(filters: ApplicationFilters) -> ColumnElement[Any]:
    tsquery = _tsquery(filters.q)
    sort = filters.sort or ApplicationSort.RELEVANCE
    if sort is ApplicationSort.RELEVANCE:
        if tsquery is None:
            return SORT_ORDER[ApplicationSort.CREATED_DESC]
        return func.ts_rank(Application.search_vector, tsquery).desc()
    return SORT_ORDER[sort]


def list_applications(
    db: Session, user_id: uuid.UUID, filters: ApplicationFilters, *, page: int, page_size: int
) -> tuple[list[Application], int]:
    query = _filtered(user_id, filters)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        _with_relations(query)
        .order_by(_order_by(filters), Application.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return list(items), total


def get_application(db: Session, user_id: uuid.UUID, application_id: uuid.UUID) -> Application:
    application = db.scalar(
        _with_relations(_owned(user_id)).where(Application.id == application_id)
    )
    if application is None:
        raise NotFoundError("Application")
    return application


def _check_company(db: Session, user_id: uuid.UUID, company_id: uuid.UUID) -> None:
    """The company must belong to the same user. Same error whether missing or not theirs."""
    try:
        get_company(db, user_id, company_id)
    except NotFoundError:
        raise InvalidInputError("Company not found") from None


def create_application(db: Session, user_id: uuid.UUID, data: ApplicationCreate) -> Application:
    _check_company(db, user_id, data.company_id)
    tags = get_owned_tags(db, user_id, data.tag_ids)
    application = Application(user_id=user_id, tags=tags, **data.model_dump(exclude={"tag_ids"}))
    db.add(application)
    db.commit()
    return get_application(db, user_id, application.id)


def update_application(
    db: Session, user_id: uuid.UUID, application_id: uuid.UUID, data: ApplicationUpdate
) -> Application:
    application = get_application(db, user_id, application_id)
    changes = data.model_dump(exclude_unset=True)

    if "company_id" in changes:
        _check_company(db, user_id, changes["company_id"])
    if "archived" in changes:
        archive = changes.pop("archived")
        if archive and application.archived_at is None:
            application.archived_at = datetime.now(UTC)
        elif not archive:
            application.archived_at = None

    salary_min = changes.get("salary_min", application.salary_min)
    salary_max = changes.get("salary_max", application.salary_max)
    if salary_min is not None and salary_max is not None and salary_min > salary_max:
        raise InvalidInputError("salary_min must not exceed salary_max")

    if "tag_ids" in changes:
        application.tags = get_owned_tags(db, user_id, changes.pop("tag_ids"))
    for field, value in changes.items():
        setattr(application, field, value)
    db.commit()
    db.refresh(application)
    return get_application(db, user_id, application.id)


def delete_application(db: Session, user_id: uuid.UUID, application_id: uuid.UUID) -> None:
    db.delete(get_application(db, user_id, application_id))
    db.commit()
