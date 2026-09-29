from collections.abc import Iterator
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
        session = Session(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            outer.rollback()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def _get_session() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_session] = _get_session
    # https so the client stores and sends the Secure session cookie.
    with TestClient(app, base_url="https://testserver") as c:
        yield c
    app.dependency_overrides.clear()
