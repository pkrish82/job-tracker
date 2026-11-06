import uuid

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from jobtrack.models import Contact
from jobtrack.schemas.contacts import ContactCreate, ContactUpdate
from jobtrack.services.companies import get_company
from jobtrack.services.errors import InvalidInputError, NotFoundError
from jobtrack.services.search import contains_pattern


def _owned(user_id: uuid.UUID) -> Select[tuple[Contact]]:
    """Every contact query starts here, so it is always scoped to the user."""
    return select(Contact).where(Contact.user_id == user_id)


def list_contacts(
    db: Session,
    user_id: uuid.UUID,
    *,
    company_id: uuid.UUID | None,
    q: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Contact], int]:
    query = _owned(user_id)
    if company_id is not None:
        query = query.where(Contact.company_id == company_id)
    if q:
        pattern = contains_pattern(q)
        query = query.where(
            or_(
                Contact.name.ilike(pattern, escape="\\"),
                Contact.title.ilike(pattern, escape="\\"),
                Contact.email.ilike(pattern, escape="\\"),
            )
        )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.options(joinedload(Contact.company))
        .order_by(func.lower(Contact.name), Contact.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return list(items), total


def _get_contact(db: Session, user_id: uuid.UUID, contact_id: uuid.UUID) -> Contact:
    contact = db.scalar(
        _owned(user_id).where(Contact.id == contact_id).options(joinedload(Contact.company))
    )
    if contact is None:
        raise NotFoundError("Contact")
    return contact


def _check_company(db: Session, user_id: uuid.UUID, company_id: uuid.UUID | None) -> None:
    """The company must belong to the same user. Same error whether missing or not theirs."""
    if company_id is None:
        return
    try:
        get_company(db, user_id, company_id)
    except NotFoundError:
        raise InvalidInputError("Company not found") from None


def create_contact(db: Session, user_id: uuid.UUID, data: ContactCreate) -> Contact:
    _check_company(db, user_id, data.company_id)
    contact = Contact(user_id=user_id, **data.model_dump())
    db.add(contact)
    db.commit()
    return _get_contact(db, user_id, contact.id)


def update_contact(
    db: Session, user_id: uuid.UUID, contact_id: uuid.UUID, data: ContactUpdate
) -> Contact:
    contact = _get_contact(db, user_id, contact_id)
    changes = data.model_dump(exclude_unset=True)
    if "company_id" in changes:
        _check_company(db, user_id, changes["company_id"])
    for field, value in changes.items():
        setattr(contact, field, value)
    db.commit()
    db.refresh(contact)
    return _get_contact(db, user_id, contact.id)


def delete_contact(db: Session, user_id: uuid.UUID, contact_id: uuid.UUID) -> None:
    db.delete(_get_contact(db, user_id, contact_id))
    db.commit()
