import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from jobtrack import jobs
from jobtrack.config import get_settings
from jobtrack.main import app
from jobtrack.models import Reminder, User
from jobtrack.services.reminders import sync_stale_reminders
from jobtrack.services.stats import get_stats
from tests.helpers import create_application, create_company

DUE = "2026-12-01T09:00:00Z"
NOW = datetime.now(UTC)
# Application rows are created "now", so running the job this far ahead finds them stale.
LATER = NOW + timedelta(days=15)
MUCH_LATER = NOW + timedelta(days=60)


@pytest.fixture
def application(alice: TestClient) -> dict[str, Any]:
    return create_application(alice, create_company(alice, "Acme")["id"], "Engineer")


def create(client: TestClient, message: str = "Send thank-you note", **fields: Any) -> Any:
    response = client.post("/reminders", json={"message": message, "due_at": DUE, **fields})
    assert response.status_code == 201, response.text
    return response.json()


def messages(client: TestClient, **params: Any) -> list[str]:
    response = client.get("/reminders", params=params)
    assert response.status_code == 200, response.text
    return [r["message"] for r in response.json()["items"]]


def open_auto(db: Session) -> list[Reminder]:
    return list(
        db.scalars(
            select(Reminder)
            .where(Reminder.auto.is_(True), Reminder.completed_at.is_(None))
            .execution_options(populate_existing=True)
        ).all()
    )


def test_create_reminder(alice: TestClient, application: dict[str, Any]) -> None:
    created = create(
        alice,
        "  Follow up  ",
        due_at="2026-12-01T10:00:00+01:00",
        application_id=application["id"],
    )

    assert created["message"] == "Follow up"
    assert created["due_at"] == "2026-12-01T09:00:00Z"
    assert created["application"] == {"id": application["id"], "role_title": "Engineer"}
    assert created["completed_at"] is None
    assert created["auto"] is False


def test_reminder_without_application(alice: TestClient) -> None:
    assert create(alice)["application"] is None


@pytest.mark.parametrize(
    "body",
    [
        {"due_at": DUE},
        {"message": "x"},
        {"message": "  ", "due_at": DUE},
        {"message": "x", "due_at": "2026-12-01T09:00:00"},  # no time zone
        {"message": "x" * 2001, "due_at": DUE},
        {"message": "x", "due_at": DUE, "auto": True},  # not a client field
        {"message": "x", "due_at": DUE, "completed_at": DUE},
    ],
)
def test_create_reminder_validation(alice: TestClient, body: dict[str, Any]) -> None:
    assert alice.post("/reminders", json=body).status_code == 422


def test_cannot_link_another_users_application(
    bob: TestClient, application: dict[str, Any]
) -> None:
    for app_id in (application["id"], str(uuid.uuid4())):
        response = bob.post(
            "/reminders", json={"message": "x", "due_at": DUE, "application_id": app_id}
        )
        assert response.status_code == 422
        assert response.json() == {"detail": "Application not found"}


def test_list_is_ordered_by_due_date_and_filterable(alice: TestClient) -> None:
    create(alice, "later", due_at="2026-12-20T00:00:00Z")
    create(alice, "soon", due_at="2026-12-01T00:00:00Z")
    done = create(alice, "done", due_at="2026-11-01T00:00:00Z")
    alice.post(f"/reminders/{done['id']}/complete")

    assert messages(alice) == ["soon", "later"]
    assert messages(alice, include_completed=True) == ["done", "soon", "later"]
    assert messages(alice, due_before="2026-12-10T00:00:00Z") == ["soon"]
    assert messages(alice, due_before="2026-12-10T00:00:00Z", include_completed=True) == [
        "done",
        "soon",
    ]
    page = alice.get("/reminders", params={"page": 2, "page_size": 1}).json()
    assert [r["message"] for r in page["items"]] == ["later"]
    assert page["total"] == 2
    assert alice.get("/reminders", params={"due_before": "2026-12-10T00:00:00"}).status_code == 422


def test_complete_keeps_the_first_time(alice: TestClient) -> None:
    created = create(alice)
    url = f"/reminders/{created['id']}/complete"

    first = alice.post(url)
    second = alice.post(url)

    assert first.status_code == second.status_code == 200
    assert first.json()["completed_at"] is not None
    assert second.json()["completed_at"] == first.json()["completed_at"]


def test_delete_reminder(alice: TestClient) -> None:
    created = create(alice)

    assert alice.delete(f"/reminders/{created['id']}").status_code == 204
    assert messages(alice) == []
    assert alice.delete(f"/reminders/{created['id']}").status_code == 404


def test_other_users_reminder_is_not_found(alice: TestClient, bob: TestClient) -> None:
    created = create(alice)

    assert messages(bob) == []
    assert bob.post(f"/reminders/{created['id']}/complete").status_code == 404
    assert bob.delete(f"/reminders/{created['id']}").status_code == 404
    assert alice.get("/reminders").json()["items"][0]["completed_at"] is None


def test_deleting_application_deletes_its_reminders(
    alice: TestClient, application: dict[str, Any]
) -> None:
    create(alice, "linked", application_id=application["id"])
    create(alice, "unlinked")

    alice.delete(f"/applications/{application['id']}")

    assert messages(alice) == ["unlinked"]


def test_job_creates_a_reminder_for_a_stale_application(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    assert sync_stale_reminders(db, LATER) == (1, 0)

    [listed] = alice.get("/reminders").json()["items"]
    assert listed["auto"] is True
    assert listed["application"] == {"id": application["id"], "role_title": "Engineer"}
    assert listed["message"] == ("No activity on Engineer at Acme for 14+ days. Time to follow up?")
    assert listed["due_at"].startswith(LATER.strftime("%Y-%m-%dT%H:%M:%S"))


def test_job_skips_recent_closed_and_archived(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    company_id = application["company"]["id"]
    rejected = create_application(alice, company_id, "Rejected")
    alice.post(f"/applications/{rejected['id']}/status", json={"to_status": "rejected"})
    archived = create_application(alice, company_id, "Archived")
    alice.patch(f"/applications/{archived['id']}", json={"archived": True})

    assert sync_stale_reminders(db, NOW) == (0, 0)  # the open one is not stale yet
    assert sync_stale_reminders(db, LATER) == (1, 0)  # only the open one, once it is

    assert [r.application_id for r in open_auto(db)] == [uuid.UUID(application["id"])]


def test_job_agrees_with_the_stats_rule(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    user_id = db.scalars(select(User.id).where(User.email == "alice@example.com")).one()

    assert get_stats(db, user_id, LATER).stale == 1
    assert sync_stale_reminders(db, LATER) == (1, 0)
    assert get_stats(db, user_id, NOW).stale == 0


def test_rerunning_the_job_changes_nothing(application: dict[str, Any], db: Session) -> None:
    assert sync_stale_reminders(db, LATER) == (1, 0)
    assert sync_stale_reminders(db, LATER) == (0, 0)
    assert sync_stale_reminders(db, MUCH_LATER) == (0, 0)
    assert len(open_auto(db)) == 1


def test_completed_reminder_does_not_come_back_without_new_activity(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    sync_stale_reminders(db, LATER)
    [listed] = alice.get("/reminders").json()["items"]
    alice.post(f"/reminders/{listed['id']}/complete")

    assert sync_stale_reminders(db, MUCH_LATER) == (0, 0)
    assert messages(alice) == []


def test_new_quiet_spell_gets_a_new_reminder(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    sync_stale_reminders(db, LATER)
    [first] = alice.get("/reminders").json()["items"]
    alice.post(f"/reminders/{first['id']}/complete")
    activity = LATER + timedelta(days=1)
    alice.post(
        f"/applications/{application['id']}/events",
        json={"kind": "note", "summary": "Called them", "occurred_at": activity.isoformat()},
    )

    assert sync_stale_reminders(db, activity + timedelta(days=13)) == (
        0,
        0,
    )  # not quiet long enough
    assert sync_stale_reminders(db, activity + timedelta(days=15)) == (1, 0)


def test_open_reminder_closes_when_activity_resumes(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    manual = create(alice, "manual", application_id=application["id"])
    sync_stale_reminders(db, LATER)
    alice.post(
        f"/applications/{application['id']}/events",
        json={"kind": "note", "summary": "Replied", "occurred_at": LATER.isoformat()},
    )

    assert sync_stale_reminders(db, LATER + timedelta(days=1)) == (0, 1)

    assert open_auto(db) == []
    # Manual reminders are the user's to manage.
    assert [r["id"] for r in alice.get("/reminders").json()["items"]] == [manual["id"]]


@pytest.mark.parametrize(
    "change",
    [
        lambda c, url: c.patch(url, json={"archived": True}),
        lambda c, url: c.post(
            f"{url}/status",
            json={"to_status": "ghosted", "occurred_at": "2020-01-01T00:00:00Z"},
        ),
    ],
)
def test_open_reminder_closes_when_application_is_archived_or_closed(
    alice: TestClient,
    application: dict[str, Any],
    db: Session,
    change: Callable[[TestClient, str], Any],
) -> None:
    sync_stale_reminders(db, LATER)
    assert change(alice, f"/applications/{application['id']}").status_code == 200

    assert sync_stale_reminders(db, LATER) == (0, 1)
    assert open_auto(db) == []


def test_job_gives_each_reminder_to_the_applications_owner(
    alice: TestClient, bob: TestClient, application: dict[str, Any], db: Session
) -> None:
    create_application(bob, create_company(bob, "Bob Corp")["id"], "Bob role")

    assert sync_stale_reminders(db, LATER) == (2, 0)

    assert messages(alice) == ["No activity on Engineer at Acme for 14+ days. Time to follow up?"]
    assert messages(bob) == ["No activity on Bob role at Bob Corp for 14+ days. Time to follow up?"]


def test_database_allows_one_open_automatic_reminder_per_application(
    application: dict[str, Any], db: Session
) -> None:
    sync_stale_reminders(db, LATER)
    existing = open_auto(db)[0]
    db.add(
        Reminder(
            user_id=existing.user_id,
            application_id=existing.application_id,
            due_at=LATER,
            message="duplicate",
            auto=True,
        )
    )

    with pytest.raises(IntegrityError, match="uq_reminders_open_auto_application_id"):
        db.flush()


def test_overlapping_run_does_not_duplicate(application: dict[str, Any], db: Session) -> None:
    """A second run that saw the same stale rows loses to the unique index, without an error."""
    sync_stale_reminders(db, LATER)
    # Make the job think no reminder exists yet while the open one still holds the index.
    db.execute(update(Reminder).values(created_at=NOW - timedelta(days=30)))

    assert sync_stale_reminders(db, LATER) == (0, 0)
    assert len(open_auto(db)) == 1


def test_stale_rule_ignores_other_applications_activity(
    alice: TestClient, application: dict[str, Any], db: Session
) -> None:
    """Guards the correlated subquery: another application's event must not count."""
    other = create_application(alice, application["company"]["id"], "Other")
    alice.post(
        f"/applications/{other['id']}/events",
        json={"kind": "note", "summary": "Busy", "occurred_at": LATER.isoformat()},
    )

    assert sync_stale_reminders(db, LATER + timedelta(days=1)) == (1, 0)
    [reminder] = open_auto(db)
    assert reminder.application_id == uuid.UUID(application["id"])


def current_scheduler() -> Any:
    return app.state.scheduler


def test_scheduler_runs_only_when_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    with TestClient(app):
        assert current_scheduler() is None

    monkeypatch.setattr(get_settings(), "scheduler_enabled", True)
    monkeypatch.setattr(jobs, "run_stale_reminders", lambda: None)
    with TestClient(app):
        scheduler = current_scheduler()
        assert scheduler.running
        [job] = scheduler.get_jobs()
        assert job.id == "stale_reminders"
        assert job.trigger.interval == timedelta(hours=24)
    assert not scheduler.running


def test_reminders_require_authentication(client: TestClient) -> None:
    reminder_id = uuid.uuid4()

    assert client.get("/reminders").status_code == 401
    assert client.post("/reminders", json={"message": "x", "due_at": DUE}).status_code == 401
    assert client.post(f"/reminders/{reminder_id}/complete").status_code == 401
    assert client.delete(f"/reminders/{reminder_id}").status_code == 401
