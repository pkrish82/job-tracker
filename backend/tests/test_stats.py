import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from jobtrack.models import Application
from tests.helpers import create_application, create_company

APPLIED_AT = datetime(2026, 9, 1, 9, 0, tzinfo=UTC)


@pytest.fixture
def company_id(alice: TestClient) -> str:
    return str(create_company(alice, "Acme")["id"])


def new_app(client: TestClient, company_id: str, title: str = "Engineer") -> str:
    return str(create_application(client, company_id, title)["id"])


def move(client: TestClient, app_id: str, to_status: str, at: datetime) -> None:
    response = client.post(
        f"/applications/{app_id}/status",
        json={"to_status": to_status, "occurred_at": at.isoformat()},
    )
    assert response.status_code == 200, response.text


def applied_app(client: TestClient, company_id: str) -> str:
    app_id = new_app(client, company_id)
    move(client, app_id, "applied", APPLIED_AT)
    return app_id


def stats(client: TestClient) -> dict[str, Any]:
    response = client.get("/stats")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def funnel(body: dict[str, Any]) -> dict[str, int]:
    return {row["status"]: row["count"] for row in body["funnel"]}


def test_empty_stats(alice: TestClient) -> None:
    body = stats(alice)

    assert [row["status"] for row in body["funnel"]] == [
        "saved",
        "applied",
        "screening",
        "interviewing",
        "offer",
        "rejected",
        "withdrawn",
        "ghosted",
    ]
    assert set(funnel(body).values()) == {0}
    assert body["total"] == body["applied"] == body["responded"] == body["stale"] == 0
    assert body["response_rate"] is None
    assert body["median_days_to_first_response"] is None
    assert body["stale_after_days"] == 14


def test_funnel_counts_current_status_including_archived(
    alice: TestClient, company_id: str
) -> None:
    new_app(alice, company_id)
    applied_app(alice, company_id)
    archived = applied_app(alice, company_id)
    alice.patch(f"/applications/{archived}", json={"archived": True})
    rejected = applied_app(alice, company_id)
    move(alice, rejected, "rejected", APPLIED_AT + timedelta(days=3))

    body = stats(alice)

    assert funnel(body) == {
        "saved": 1,
        "applied": 2,
        "screening": 0,
        "interviewing": 0,
        "offer": 0,
        "rejected": 1,
        "withdrawn": 0,
        "ghosted": 0,
    }
    assert body["total"] == 4


def test_response_rate_and_median(alice: TestClient, company_id: str) -> None:
    fast = applied_app(alice, company_id)
    move(alice, fast, "screening", APPLIED_AT + timedelta(days=2))
    slow = applied_app(alice, company_id)
    move(alice, slow, "rejected", APPLIED_AT + timedelta(days=6))
    applied_app(alice, company_id)  # no response
    ghosted = applied_app(alice, company_id)
    move(alice, ghosted, "ghosted", APPLIED_AT + timedelta(days=30))  # not a response
    new_app(alice, company_id)  # never applied: not in the denominator

    body = stats(alice)

    assert (body["applied"], body["responded"]) == (4, 2)
    assert body["response_rate"] == 0.5
    assert body["median_days_to_first_response"] == 4.0  # median of 2 and 6


def test_only_the_first_response_counts(alice: TestClient, company_id: str) -> None:
    app_id = applied_app(alice, company_id)
    move(alice, app_id, "screening", APPLIED_AT + timedelta(days=1, hours=12))
    move(alice, app_id, "interviewing", APPLIED_AT + timedelta(days=10))
    move(alice, app_id, "offer", APPLIED_AT + timedelta(days=20))

    body = stats(alice)

    assert body["responded"] == 1
    assert body["median_days_to_first_response"] == 1.5


def test_response_before_applied_at_is_ignored(alice: TestClient, company_id: str) -> None:
    app_id = new_app(alice, company_id)
    move(alice, app_id, "screening", APPLIED_AT - timedelta(days=5))  # recruiter reached out
    alice.patch(f"/applications/{app_id}", json={"applied_at": APPLIED_AT.isoformat()})

    body = stats(alice)

    assert (body["applied"], body["responded"]) == (1, 0)
    assert body["response_rate"] == 0.0


def age(db: Session, app_id: str, days: int) -> None:
    """Backdate created_at; there is no API for it."""
    db.execute(
        update(Application)
        .where(Application.id == uuid.UUID(app_id))
        .values(created_at=datetime.now(UTC) - timedelta(days=days))
    )


def test_stale_counts_quiet_open_applications(
    alice: TestClient, company_id: str, db: Session
) -> None:
    now = datetime.now(UTC)

    quiet = new_app(alice, company_id, "quiet")
    age(db, quiet, 20)

    recently_active = new_app(alice, company_id, "active")
    age(db, recently_active, 20)
    alice.post(
        f"/applications/{recently_active}/events",
        json={"kind": "note", "summary": "Followed up", "occurred_at": now.isoformat()},
    )

    old_event_only = new_app(alice, company_id, "old event")
    age(db, old_event_only, 30)
    move(alice, old_event_only, "applied", now - timedelta(days=15))

    closed = new_app(alice, company_id, "closed")
    age(db, closed, 30)
    move(alice, closed, "rejected", now - timedelta(days=20))

    archived = new_app(alice, company_id, "archived")
    age(db, archived, 30)
    alice.patch(f"/applications/{archived}", json={"archived": True})

    new_app(alice, company_id, "brand new")

    assert stats(alice)["stale"] == 2  # quiet, old event only


def test_stats_are_scoped_to_the_user(alice: TestClient, bob: TestClient, company_id: str) -> None:
    bobs = applied_app(bob, create_company(bob, "Bob Corp")["id"])
    move(bob, bobs, "offer", APPLIED_AT + timedelta(days=1))
    new_app(alice, company_id)

    body = stats(alice)

    assert body["total"] == 1
    assert (body["applied"], body["responded"]) == (0, 0)
    assert funnel(body)["offer"] == 0


def test_stats_require_authentication(client: TestClient) -> None:
    assert client.get("/stats").status_code == 401
