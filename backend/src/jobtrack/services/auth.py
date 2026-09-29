from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from jobtrack.auth import hash_password, hash_session_token, new_session_token, verify_password
from jobtrack.config import get_settings
from jobtrack.models import User, UserSession


class EmailAlreadyRegisteredError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


def normalize_email(email: str) -> str:
    return email.strip().lower()


def register_user(db: Session, email: str, password: str) -> User:
    email = normalize_email(email)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise EmailAlreadyRegisteredError
    user = User(email=email, password_hash=hash_password(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # lost a race with a concurrent registration
        db.rollback()
        raise EmailAlreadyRegisteredError from exc
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    # Always verify, even for an unknown email, so timing doesn't reveal which exist.
    valid = verify_password(password, user.password_hash if user else None)
    if user is None or not valid:
        raise InvalidCredentialsError
    return user


def create_session(db: Session, user: User) -> tuple[str, datetime]:
    """Start a session and return the raw cookie token and its expiry."""
    token = new_session_token()
    expires_at = datetime.now(UTC) + timedelta(days=get_settings().session_ttl_days)
    db.add(
        UserSession(token_hash=hash_session_token(token), user_id=user.id, expires_at=expires_at)
    )
    db.commit()
    return token, expires_at


def get_user_for_session(db: Session, token: str) -> User | None:
    return db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.expires_at > datetime.now(UTC),
        )
    )


def end_session(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == hash_session_token(token)))
    db.commit()
