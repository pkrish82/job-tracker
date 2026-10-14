import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from jobtrack.models import Event, EventKind
from tests.helpers import create_application, create_company


@pytest.fixture
def application(alice: TestClient) -> dict[str, Any]:
    return create_application(alice, create_company(alice, "Acme")["id"])


def change_status(client: TestClient, app_id: str, to_status: str, **fields: Any) -> Any:
    return client.post(f"/applications/{app_id}/status", json={"to_status": to_status, **fields})


def events(client: TestClient, app_id: str, **params: Any) -> dict[str, Any]:
    response = client.get(f"/applications/{app_id}/events", params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_change_status_updates_application_and_appends_event(
    alice: TestClient, application: dict[str, Any]
) -> None:
    response = change_status(
        alice,
        application["id"],
        "screening",
        occurred_at="2026-09-03T10:00:00+02:00",
        summary="Recruiter replied",
    )

    assert response.status_code == 200
    assert response.json()["status"] == "screening"
    timeline = events(alice, application["id"])
    assert timeline["total"] == 1
    event = timeline["items"][0]
    assert event["kind"] == "status_change"
    assert (event["from_status"], event["to_status"]) == ("saved", "screening")
    assert event["occurred_at"] == "2026-09-03T08:00:00Z"
    assert event["summary"] == "Recruiter replied"


def test_status_changes_chain_from_status(alice: TestClient, application: dict[str, Any]) -> None:
    change_status(alice, application["id"], "applied", occurred_at="2026-09-01T00:00:00Z")
    change_status(alice, application["id"], "interviewing", occurred_at="2026-09-05T00:00:00Z")

    pairs = [(e["from_status"], e["to_status"]) for e in events(alice, application["id"])["items"]]

    assert pairs == [("applied", "interviewing"), ("saved", "applied")]  # newest first


def test_moving_to_applied_fills_applied_at_once(
    alice: TestClient, application: dict[str, Any]
) -> None:
    first = change_status(alice, application["id"], "applied", occurred_at="2026-09-01T09:00:00Z")
    change_status(alice, application["id"], "saved")
    again = change_status(alice, application["id"], "applied", occurred_at="2026-09-20T09:00:00Z")

    assert first.json()["applied_at"] == "2026-09-01T09:00:00Z"
    assert again.json()["applied_at"] == "2026-09-01T09:00:00Z"  # not overwritten


def test_existing_applied_at_is_kept(alice: TestClient) -> None:
    created = create_application(
        alice, create_company(alice)["id"], applied_at="2026-08-15T12:00:00Z"
    )

    response = change_status(alice, created["id"], "applied", occurred_at="2026-09-01T00:00:00Z")

    assert response.json()["applied_at"] == "2026-08-15T12:00:00Z"


def test_change_to_same_status_is_rejected(alice: TestClient, application: dict[str, Any]) -> None:
    response = change_status(alice, application["id"], "saved")

    assert response.status_code == 422
    assert response.json() == {"detail": "Application is already saved"}
    assert events(alice, application["id"])["total"] == 0


@pytest.mark.parametrize(
    "body",
    [
        {"to_status": "hired"},
        {"to_status": "applied", "occurred_at": "2026-09-01T00:00:00"},  # naive
        {"to_status": "applied", "summary": ""},
        {"to_status": "applied", "from_status": "saved"},  # not a client field
        {},
    ],
)
def test_change_status_validation(
    alice: TestClient, application: dict[str, Any], body: dict[str, Any]
) -> None:
    response = alice.post(f"/applications/{application['id']}/status", json=body)

    assert response.status_code == 422


def test_add_manual_event(alice: TestClient, application: dict[str, Any]) -> None:
    response = alice.post(
        f"/applications/{application['id']}/events",
        json={"kind": "interview", "occurred_at": "2026-09-10T14:00:00Z", "summary": "Tech screen"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["kind"] == "interview"
    assert body["from_status"] is None and body["to_status"] is None
    # A manual event does not change the status.
    assert alice.get(f"/applications/{application['id']}").json()["status"] == "saved"


def test_manual_event_defaults_occurred_at_to_now(
    alice: TestClient, application: dict[str, Any]
) -> None:
    response = alice.post(
        f"/applications/{application['id']}/events", json={"kind": "note", "summary": "Hi"}
    )

    assert response.status_code == 201
    assert response.json()["occurred_at"].endswith("Z")


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "status_change", "summary": "sneaky"},
        {"kind": "note"},  # summary is required
        {"kind": "note", "summary": "   "},
        {"kind": "meeting", "summary": "x"},
        {"kind": "note", "summary": "x", "to_status": "offer"},
    ],
)
def test_add_event_validation(
    alice: TestClient, application: dict[str, Any], body: dict[str, Any]
) -> None:
    response = alice.post(f"/applications/{application['id']}/events", json=body)

    assert response.status_code == 422


def test_events_are_newest_first_and_paginated(
    alice: TestClient, application: dict[str, Any]
) -> None:
    for day in (3, 1, 2):
        alice.post(
            f"/applications/{application['id']}/events",
            json={
                "kind": "note",
                "summary": f"day {day}",
                "occurred_at": f"2026-09-0{day}T00:00:00Z",
            },
        )

    first = events(alice, application["id"], page_size=2)
    second = events(alice, application["id"], page_size=2, page=2)

    assert [e["summary"] for e in first["items"]] == ["day 3", "day 2"]
    assert [e["summary"] for e in second["items"]] == ["day 1"]
    assert first["total"] == 3


def test_other_users_application_history_is_not_found(
    alice: TestClient, bob: TestClient, application: dict[str, Any]
) -> None:
    app_id = application["id"]

    assert change_status(bob, app_id, "offer").status_code == 404
    assert bob.get(f"/applications/{app_id}/events").status_code == 404
    note = {"kind": "note", "summary": "x"}
    assert bob.post(f"/applications/{app_id}/events", json=note).status_code == 404
    assert alice.get(f"/applications/{app_id}").json()["status"] == "saved"
    assert events(alice, app_id)["total"] == 0


def test_unknown_application_is_not_found(alice: TestClient) -> None:
    missing = uuid.uuid4()

    assert change_status(alice, str(missing), "applied").status_code == 404
    assert alice.get(f"/applications/{missing}/events").status_code == 404


def test_deleting_application_deletes_its_events(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    change_status(alice, application["id"], "applied")

    alice.delete(f"/applications/{application['id']}")

    assert db.scalars(select(Event)).all() == []


def test_database_rejects_inconsistent_status_change_rows(
    application: dict[str, Any], db: Session
) -> None:
    db.add(
        Event(
            application_id=uuid.UUID(application["id"]),
            kind=EventKind.STATUS_CHANGE,  # missing from_status / to_status
            occurred_at=datetime.now(UTC),
        )
    )

    with pytest.raises(IntegrityError, match="ck_events_status_change_fields"):
        db.flush()


def test_history_requires_authentication(client: TestClient) -> None:
    app_id = uuid.uuid4()

    assert (
        client.post(f"/applications/{app_id}/status", json={"to_status": "applied"}).status_code
        == 401
    )
    assert client.get(f"/applications/{app_id}/events").status_code == 401
    assert client.post(f"/applications/{app_id}/events", json={}).status_code == 401
