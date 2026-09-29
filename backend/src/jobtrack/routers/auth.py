from fastapi import APIRouter, HTTPException, Response, status

from jobtrack.auth import clear_session_cookie, set_session_cookie
from jobtrack.deps import CurrentUser, DbSession, SessionToken
from jobtrack.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from jobtrack.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: DbSession, response: Response) -> UserResponse:
    try:
        user = auth_service.register_user(db, body.email, body.password)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Email is already registered"
        ) from None
    token, expires_at = auth_service.create_session(db, user)
    set_session_cookie(response, token, expires_at)
    return UserResponse.model_validate(user)


@router.post("/login")
def login(body: LoginRequest, db: DbSession, response: Response) -> UserResponse:
    try:
        user = auth_service.authenticate(db, body.email, body.password)
    except auth_service.InvalidCredentialsError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        ) from None
    token, expires_at = auth_service.create_session(db, user)
    set_session_cookie(response, token, expires_at)
    return UserResponse.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(_user: CurrentUser, db: DbSession, token: SessionToken = None) -> Response:
    if token:
        auth_service.end_session(db, token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response)
    return response


@router.get("/me")
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
