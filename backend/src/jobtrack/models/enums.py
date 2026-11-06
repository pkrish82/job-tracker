"""Enums stored as text with a CHECK constraint (not Postgres native enums).

Alembic does not autogenerate CHECK constraint changes: adding or removing a value needs
a hand-written migration that drops and recreates the constraint.
"""

from enum import StrEnum

from sqlalchemy import Enum


class ApplicationStatus(StrEnum):
    SAVED = "saved"
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    GHOSTED = "ghosted"


class WorkMode(StrEnum):
    ONSITE = "onsite"
    HYBRID = "hybrid"
    REMOTE = "remote"


class Source(StrEnum):
    LINKEDIN = "linkedin"
    REFERRAL = "referral"
    RECRUITER = "recruiter"
    DIRECT = "direct"
    OTHER = "other"


class EventKind(StrEnum):
    STATUS_CHANGE = "status_change"
    INTERVIEW = "interview"
    EMAIL = "email"
    CALL = "call"
    NOTE = "note"


class DocumentKind(StrEnum):
    RESUME = "resume"
    COVER_LETTER = "cover_letter"
    PORTFOLIO = "portfolio"


def text_enum(enum: type[StrEnum], name: str) -> Enum:
    """A VARCHAR column type holding the enum's values, with a CHECK constraint `ck_*_<name>`."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=max(len(member.value) for member in enum),
        values_callable=lambda e: [member.value for member in e],
        validate_strings=True,
    )
