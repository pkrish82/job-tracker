import uuid

from sqlalchemy import Select, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from jobtrack.models import Application, Company
from jobtrack.schemas.companies import CompanyCreate, CompanyUpdate
from jobtrack.services.errors import ConflictError, NotFoundError
from jobtrack.services.search import contains_pattern

DUPLICATE_NAME = "You already have a company with this name"


def _owned(user_id: uuid.UUID) -> Select[tuple[Company]]:
    """Every company query starts here, so it is always scoped to the user."""
    return select(Company).where(Company.user_id == user_id)


def list_companies(
    db: Session, user_id: uuid.UUID, *, q: str | None, page: int, page_size: int
) -> tuple[list[Company], int]:
    query = _owned(user_id)
    if q:
        query = query.where(Company.name.ilike(contains_pattern(q), escape="\\"))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(func.lower(Company.name), Company.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return list(items), total


def get_company(db: Session, user_id: uuid.UUID, company_id: uuid.UUID) -> Company:
    company = db.scalar(_owned(user_id).where(Company.id == company_id))
    if company is None:
        raise NotFoundError("Company")
    return company


def _name_taken(db: Session, user_id: uuid.UUID, name: str, exclude: uuid.UUID | None) -> bool:
    query = _owned(user_id).where(Company.name == name)
    if exclude is not None:
        query = query.where(Company.id != exclude)
    return db.scalar(select(query.exists())) or False


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:  # lost a race on the (user_id, name) unique constraint
        db.rollback()
        raise ConflictError(DUPLICATE_NAME) from exc


def create_company(db: Session, user_id: uuid.UUID, data: CompanyCreate) -> Company:
    if _name_taken(db, user_id, data.name, exclude=None):
        raise ConflictError(DUPLICATE_NAME)
    company = Company(user_id=user_id, **data.model_dump())
    db.add(company)
    _commit_or_conflict(db)
    db.refresh(company)
    return company


def update_company(
    db: Session, user_id: uuid.UUID, company_id: uuid.UUID, data: CompanyUpdate
) -> Company:
    company = get_company(db, user_id, company_id)
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and _name_taken(db, user_id, changes["name"], exclude=company.id):
        raise ConflictError(DUPLICATE_NAME)
    for field, value in changes.items():
        setattr(company, field, value)
    _commit_or_conflict(db)
    db.refresh(company)
    return company


def delete_company(db: Session, user_id: uuid.UUID, company_id: uuid.UUID) -> None:
    company = get_company(db, user_id, company_id)
    in_use = select(
        exists().where(Application.company_id == company.id, Application.user_id == user_id)
    )
    if db.scalar(in_use):
        raise ConflictError("Company has applications; delete or move them first")
    db.delete(company)
    db.commit()
