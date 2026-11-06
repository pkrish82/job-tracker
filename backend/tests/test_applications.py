import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_application, create_company


@pytest.fixture
def acme(alice: TestClient) -> dict[str, Any]:
    return create_company(alice, "Acme")


def titles(response_json: dict[str, Any]) -> list[str]:
    return [item["role_title"] for item in response_json["items"]]


def test_create_application(alice: TestClient, acme: dict[str, Any]) -> None:
    response = alice.post(
        "/applications",
        json={
            "company_id": acme["id"],
            "role_title": "Backend Engineer",
            "work_mode": "remote",
            "source": "referral",
            "salary_min": 100_000,
            "salary_max": 120_000,
            "currency": "usd",
            "applied_at": "2026-09-01T09:30:00+02:00",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "saved"
    assert body["company"] == {"id": acme["id"], "name": "Acme"}
    assert body["currency"] == "USD"
    assert body["applied_at"] == "2026-09-01T07:30:00Z"
    assert body["archived_at"] is None


@pytest.mark.parametrize(
    "fields",
    [
        {"salary_min": 200, "salary_max": 100},
        {"salary_min": -1},
        {"currency": "US"},
        {"work_mode": "sometimes"},
        {"applied_at": "2026-09-01T09:30:00"},  # naive datetime
        {"status": "offer"},  # status is not settable here
        {"role_title": ""},
    ],
)
def test_create_application_validation(
    alice: TestClient, acme: dict[str, Any], fields: dict[str, Any]
) -> None:
    body = {"company_id": acme["id"], "role_title": "Engineer", **fields}

    assert alice.post("/applications", json=body).status_code == 422


def test_create_application_with_another_users_company_is_rejected(
    alice: TestClient, bob: TestClient
) -> None:
    bobs_company = create_company(bob, "Bob Corp")

    response = alice.post(
        "/applications", json={"company_id": bobs_company["id"], "role_title": "Engineer"}
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "Company not found"}


def test_get_application(alice: TestClient, acme: dict[str, Any]) -> None:
    created = create_application(alice, acme["id"])

    response = alice.get(f"/applications/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_user_a_gets_404_for_user_b_application(alice: TestClient, bob: TestClient) -> None:
    bobs = create_application(bob, create_company(bob, "Bob Corp")["id"])

    assert alice.get(f"/applications/{bobs['id']}").status_code == 404
    assert alice.patch(f"/applications/{bobs['id']}", json={"role_title": "x"}).status_code == 404
    assert alice.delete(f"/applications/{bobs['id']}").status_code == 404
    # Indistinguishable from an id that does not exist at all.
    missing = alice.get(f"/applications/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert alice.get(f"/applications/{bobs['id']}").json() == missing.json()
    # Bob's application is untouched.
    assert bob.get(f"/applications/{bobs['id']}").json()["role_title"] == bobs["role_title"]


def test_list_only_shows_own_applications(
    alice: TestClient, bob: TestClient, acme: dict[str, Any]
) -> None:
    create_application(alice, acme["id"], "Alice role")
    create_application(bob, create_company(bob, "Bob Corp")["id"], "Bob role")

    body = alice.get("/applications").json()

    assert titles(body) == ["Alice role"]
    assert body["total"] == 1


def test_list_filters(alice: TestClient, acme: dict[str, Any]) -> None:
    globex = create_company(alice, "Globex")
    engineer = create_application(alice, acme["id"], "Engineer")
    create_application(alice, acme["id"], "Designer")
    create_application(alice, globex["id"], "Manager")
    alice.post(f"/applications/{engineer['id']}/status", json={"to_status": "applied"})

    by_status = alice.get("/applications", params={"status": "applied"}).json()
    by_company = alice.get(
        "/applications", params={"company_id": globex["id"], "sort": "role_title"}
    ).json()
    by_title = alice.get("/applications", params={"q": "desig"}).json()
    by_company_name = alice.get(
        "/applications", params={"q": "GLOBEX", "sort": "role_title"}
    ).json()

    assert titles(by_status) == ["Engineer"]
    assert titles(by_company) == ["Manager"]
    assert titles(by_title) == ["Designer"]
    assert titles(by_company_name) == ["Manager"]


def test_list_sort_and_pagination(alice: TestClient, acme: dict[str, Any]) -> None:
    for title in ("charlie", "Alpha", "bravo", "Delta", "echo"):
        create_application(alice, acme["id"], title)

    ascending = alice.get("/applications", params={"sort": "role_title"}).json()
    descending = alice.get("/applications", params={"sort": "-role_title"}).json()
    page_2 = alice.get(
        "/applications", params={"sort": "role_title", "page": 2, "page_size": 2}
    ).json()

    assert titles(ascending) == ["Alpha", "bravo", "charlie", "Delta", "echo"]
    assert titles(descending) == ["echo", "Delta", "charlie", "bravo", "Alpha"]
    assert titles(page_2) == ["charlie", "Delta"]
    assert page_2["total"] == 5


def test_list_rejects_bad_query_params(alice: TestClient) -> None:
    assert alice.get("/applications", params={"sort": "salary"}).status_code == 422
    assert alice.get("/applications", params={"status": "nope"}).status_code == 422
    assert alice.get("/applications", params={"page_size": 101}).status_code == 422
    assert alice.get("/applications", params={"page": 0}).status_code == 422


def test_sort_by_applied_at_puts_unapplied_last(alice: TestClient, acme: dict[str, Any]) -> None:
    create_application(alice, acme["id"], "never")
    create_application(alice, acme["id"], "early", applied_at="2026-01-01T00:00:00Z")
    create_application(alice, acme["id"], "late", applied_at="2026-06-01T00:00:00Z")

    newest = alice.get("/applications", params={"sort": "-applied_at"}).json()
    oldest = alice.get("/applications", params={"sort": "applied_at"}).json()

    assert titles(newest) == ["late", "early", "never"]
    assert titles(oldest) == ["early", "late", "never"]


@pytest.mark.parametrize(
    "job_url", ["javascript:alert(1)", "JAVASCRIPT:alert(1)", "jobs.acme.com", "ftp://acme.com"]
)
def test_job_url_must_be_http_or_https(
    alice: TestClient, acme: dict[str, Any], job_url: str
) -> None:
    created = create_application(alice, acme["id"])
    body = {"company_id": acme["id"], "role_title": "Engineer", "job_url": job_url}

    assert alice.post("/applications", json=body).status_code == 422
    assert (
        alice.patch(f"/applications/{created['id']}", json={"job_url": job_url}).status_code == 422
    )


def test_job_url_accepts_http_and_https_and_can_be_cleared(
    alice: TestClient, acme: dict[str, Any]
) -> None:
    created = create_application(alice, acme["id"], job_url="https://acme.com/jobs/1")
    url = f"/applications/{created['id']}"

    assert created["job_url"] == "https://acme.com/jobs/1"
    assert alice.patch(url, json={"job_url": "http://acme.com/2"}).status_code == 200
    assert alice.patch(url, json={"job_url": None}).json()["job_url"] is None


def test_update_application(alice: TestClient, acme: dict[str, Any]) -> None:
    created = create_application(alice, acme["id"], location="Berlin")

    response = alice.patch(
        f"/applications/{created['id']}", json={"role_title": "Staff Engineer", "location": None}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["role_title"] == "Staff Engineer"
    assert body["location"] is None
    assert body["status"] == "saved"


def test_update_application_validation(alice: TestClient, acme: dict[str, Any]) -> None:
    created = create_application(alice, acme["id"], salary_min=100, salary_max=200)
    url = f"/applications/{created['id']}"

    assert alice.patch(url, json={"status": "offer"}).status_code == 422
    assert alice.patch(url, json={"role_title": None}).status_code == 422
    assert alice.patch(url, json={"company_id": None}).status_code == 422
    # Checked against the stored salary_max, not just the request body.
    too_high = alice.patch(url, json={"salary_min": 300})
    assert too_high.status_code == 422
    assert too_high.json() == {"detail": "salary_min must not exceed salary_max"}


def test_move_application_to_another_company(alice: TestClient, bob: TestClient) -> None:
    acme = create_company(alice, "Acme")
    globex = create_company(alice, "Globex")
    bobs_company = create_company(bob, "Bob Corp")
    created = create_application(alice, acme["id"])
    url = f"/applications/{created['id']}"

    moved = alice.patch(url, json={"company_id": globex["id"]})
    stolen = alice.patch(url, json={"company_id": bobs_company["id"]})

    assert moved.json()["company"] == {"id": globex["id"], "name": "Globex"}
    assert stolen.status_code == 422


def test_archive_and_unarchive(alice: TestClient, acme: dict[str, Any]) -> None:
    created = create_application(alice, acme["id"])
    url = f"/applications/{created['id']}"

    archived = alice.patch(url, json={"archived": True}).json()
    assert archived["archived_at"] is not None
    assert alice.get("/applications").json()["total"] == 0
    assert titles(alice.get("/applications", params={"archived": True}).json()) == [
        created["role_title"]
    ]

    unarchived = alice.patch(url, json={"archived": False}).json()
    assert unarchived["archived_at"] is None
    assert alice.get("/applications").json()["total"] == 1


def test_delete_application(alice: TestClient, acme: dict[str, Any]) -> None:
    created = create_application(alice, acme["id"])

    assert alice.delete(f"/applications/{created['id']}").status_code == 204
    assert alice.get(f"/applications/{created['id']}").status_code == 404


def test_applications_require_authentication(client: TestClient) -> None:
    assert client.get("/applications").status_code == 401
    assert client.get(f"/applications/{uuid.uuid4()}").status_code == 401
    assert client.post("/applications", json={}).status_code == 401
