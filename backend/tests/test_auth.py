from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from jobtrack.auth import SESSION_COOKIE, hash_session_token
from jobtrack.models import User, UserSession

EMAIL = "ada@example.com"
PASSWORD = "correct horse battery"


def register(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> None:
    response = client.post("/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201, response.text


def test_register_creates_user_and_logs_in(client: TestClient, db: Session) -> None:
    response = client.post(
        "/auth/register", json={"email": "Ada@Example.com", "password": PASSWORD}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert set(body) == {"id", "email", "created_at"}

    set_cookie = response.headers["set-cookie"]
    assert f"{SESSION_COOKIE}=" in set_cookie
    for attr in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert attr in set_cookie

    assert client.get("/auth/me").json()["email"] == EMAIL

    user = db.scalars(select(User)).one()
    assert user.password_hash.startswith("$argon2")


def test_register_duplicate_email_is_case_insensitive(client: TestClient) -> None:
    register(client)

    response = client.post(
        "/auth/register", json={"email": "ADA@example.com", "password": PASSWORD}
    )

    assert response.status_code == 409


def test_register_rejects_short_password(client: TestClient) -> None:
    response = client.post("/auth/register", json={"email": EMAIL, "password": "short"})

    assert response.status_code == 422


def test_login_sets_session(client: TestClient) -> None:
    register(client)
    client.cookies.clear()

    response = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["email"] == EMAIL
    assert client.get("/auth/me").status_code == 200


def test_login_bad_credentials_give_the_same_401(client: TestClient) -> None:
    register(client)
    client.cookies.clear()

    wrong_password = client.post("/auth/login", json={"email": EMAIL, "password": "nope-nope"})
    unknown_email = client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert SESSION_COOKIE not in client.cookies


def test_me_requires_authentication(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401


def test_me_rejects_unknown_token(client: TestClient) -> None:
    client.cookies.set(SESSION_COOKIE, "not-a-real-token")

    assert client.get("/auth/me").status_code == 401


def test_only_token_hash_is_stored(client: TestClient, db: Session) -> None:
    register(client)
    token = client.cookies[SESSION_COOKIE]

    stored = db.scalars(select(UserSession.token_hash)).one()

    assert stored != token
    assert stored == hash_session_token(token)


def test_expired_session_is_rejected(client: TestClient, db: Session) -> None:
    register(client)
    db.execute(update(UserSession).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))

    assert client.get("/auth/me").status_code == 401


def test_logout_revokes_session_server_side(client: TestClient) -> None:
    register(client)
    token = client.cookies[SESSION_COOKIE]

    response = client.post("/auth/logout")

    assert response.status_code == 204
    assert client.get("/auth/me").status_code == 401
    # Replaying the old cookie must not work: the session row is gone.
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get("/auth/me").status_code == 401


def test_logout_requires_authentication(client: TestClient) -> None:
    assert client.post("/auth/logout").status_code == 401
