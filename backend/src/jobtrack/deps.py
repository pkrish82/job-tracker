from dataclasses import dataclass
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from jobtrack.auth import SESSION_COOKIE
from jobtrack.db import get_session
from jobtrack.models import User
from jobtrack.services import auth as auth_service

DbSession = Annotated[Session, Depends(get_session)]
SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


def get_current_user(db: DbSession, token: SessionToken = None) -> User:
    user = auth_service.get_user_for_session(db, token) if token else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int


def get_pagination(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Pagination:
    return Pagination(page=page, page_size=page_size)


PageParams = Annotated[Pagination, Depends(get_pagination)]
