from collections.abc import Callable, Iterator
from contextlib import ExitStack
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from jobtrack.config import get_settings
from jobtrack.db import get_session
from jobtrack.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_URL = make_url(get_settings().database_url).set(database="jobtrack_test")


@pytest.fixture(autouse=True)
def upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep test uploads out of the real upload directory."""
    path = tmp_path / "uploads"
    monkeypatch.setattr(get_settings(), "upload_dir", path)
    return path


@pytest.fixture(autouse=True)
def no_scheduler(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test clients start the app; its scheduler must never touch the development database."""
    monkeypatch.setattr(get_settings(), "scheduler_enabled", False)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Recreate the test database once per run and migrate it to head."""
    admin = create_engine(TEST_DB_URL.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{TEST_DB_URL.database}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{TEST_DB_URL.database}"'))
    admin.dispose()

    # Running the real migrations also tests them.
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    url = TEST_DB_URL.render_as_string(hide_password=False)
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")

    test_engine = create_engine(TEST_DB_URL)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """A session inside a transaction that is rolled back after each test.

    Service-layer commits become savepoints, so tests stay isolated.
    """
    with engine.connect() as conn:
        outer = conn.begin()
        # expire_on_commit=False matches jobtrack.db.SessionLocal.
        session = Session(
            bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        try:
            yield session
        finally:
            session.close()
            outer.rollback()


@pytest.fixture
def client_factory(db: Session) -> Iterator[Callable[[], TestClient]]:
    """Makes independent clients (separate cookie jars) that share the test session."""

    def _get_session() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_session] = _get_session
    with ExitStack() as stack:

        def make() -> TestClient:
            # https so the client stores and sends the Secure session cookie.
            return stack.enter_context(TestClient(app, base_url="https://testserver"))

        yield make
    app.dependency_overrides.clear()


@pytest.fixture
def client(client_factory: Callable[[], TestClient]) -> TestClient:
    """An unauthenticated client."""
    return client_factory()


def _signed_in(client: TestClient, email: str) -> TestClient:
    response = client.post(
        "/auth/register", json={"email": email, "password": "correct horse battery"}
    )
    assert response.status_code == 201, response.text
    return client


@pytest.fixture
def alice(client_factory: Callable[[], TestClient]) -> TestClient:
    return _signed_in(client_factory(), "alice@example.com")


@pytest.fixture
def bob(client_factory: Callable[[], TestClient]) -> TestClient:
    return _signed_in(client_factory(), "bob@example.com")
