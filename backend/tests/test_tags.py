import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_application, create_company


def create_tag(client: TestClient, name: str) -> dict[str, Any]:
    response = client.post("/tags", json={"name": name})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.fixture
def company(alice: TestClient) -> dict[str, Any]:
    return create_company(alice, "Acme")


def names(application: dict[str, Any]) -> list[str]:
    return [tag["name"] for tag in application["tags"]]


def test_create_and_list_tags(alice: TestClient) -> None:
    for name in ("remote", "Dream job", "  urgent  "):
        create_tag(alice, name)

    body = alice.get("/tags").json()

    assert [t["name"] for t in body["items"]] == ["Dream job", "remote", "urgent"]
    assert set(body["items"][0]) == {"id", "name"}
    assert body["total"] == 3
    paged = alice.get("/tags", params={"page": 2, "page_size": 2}).json()
    assert [t["name"] for t in paged["items"]] == ["urgent"]


def test_tag_validation_and_duplicates(alice: TestClient, bob: TestClient) -> None:
    create_tag(alice, "remote")

    assert alice.post("/tags", json={"name": "remote"}).status_code == 409
    assert alice.post("/tags", json={"name": "   "}).status_code == 422
    assert alice.post("/tags", json={"name": "x" * 51}).status_code == 422
    # Tag names are per user.
    assert bob.post("/tags", json={"name": "remote"}).status_code == 201


def test_tags_are_scoped_to_the_user(alice: TestClient, bob: TestClient) -> None:
    tag = create_tag(alice, "remote")

    assert bob.get("/tags").json()["total"] == 0
    assert bob.delete(f"/tags/{tag['id']}").status_code == 404
    assert alice.get("/tags").json()["total"] == 1


def test_attach_tags_on_create_and_replace_on_update(
    alice: TestClient, company: dict[str, Any]
) -> None:
    remote = create_tag(alice, "remote")
    urgent = create_tag(alice, "Urgent")
    dream = create_tag(alice, "dream")

    created = create_application(
        alice, company["id"], tag_ids=[remote["id"], urgent["id"], remote["id"]]
    )
    assert names(created) == ["remote", "Urgent"]
    url = f"/applications/{created['id']}"
    assert names(alice.get(url).json()) == ["remote", "Urgent"]

    replaced = alice.patch(url, json={"tag_ids": [dream["id"], urgent["id"]]}).json()
    assert names(replaced) == ["dream", "Urgent"]
    assert names(alice.get(url).json()) == ["dream", "Urgent"]

    # Editing other fields leaves tags alone; an empty list clears them.
    assert names(alice.patch(url, json={"role_title": "Staff"}).json()) == ["dream", "Urgent"]
    assert names(alice.patch(url, json={"tag_ids": []}).json()) == []
    assert alice.patch(url, json={"tag_ids": None}).status_code == 422


def test_status_change_response_includes_tags(alice: TestClient, company: dict[str, Any]) -> None:
    tag = create_tag(alice, "remote")
    created = create_application(alice, company["id"], tag_ids=[tag["id"]])

    response = alice.post(f"/applications/{created['id']}/status", json={"to_status": "applied"})

    assert names(response.json()) == ["remote"]


def test_cannot_attach_another_users_or_unknown_tag(
    alice: TestClient, bob: TestClient, company: dict[str, Any]
) -> None:
    bobs = create_tag(bob, "bob's")
    created = create_application(alice, company["id"])
    url = f"/applications/{created['id']}"

    for tag_id in (bobs["id"], str(uuid.uuid4())):
        on_create = alice.post(
            "/applications",
            json={"company_id": company["id"], "role_title": "Engineer", "tag_ids": [tag_id]},
        )
        on_update = alice.patch(url, json={"tag_ids": [tag_id]})
        assert on_create.status_code == on_update.status_code == 422
        assert on_update.json() == {"detail": "Tag not found"}
    assert names(alice.get(url).json()) == []


def test_filter_applications_by_tag(alice: TestClient, company: dict[str, Any]) -> None:
    remote = create_tag(alice, "remote")
    urgent = create_tag(alice, "urgent")
    create_application(alice, company["id"], "Both", tag_ids=[remote["id"], urgent["id"]])
    create_application(alice, company["id"], "Remote only", tag_ids=[remote["id"]])
    create_application(alice, company["id"], "Neither")

    def titles(tag: str) -> list[str]:
        body = alice.get("/applications", params={"tag": tag, "sort": "role_title"}).json()
        assert body["total"] == len(body["items"])
        return [a["role_title"] for a in body["items"]]

    assert titles(remote["id"]) == ["Both", "Remote only"]
    assert titles(urgent["id"]) == ["Both"]
    assert titles(str(uuid.uuid4())) == []
    assert alice.get("/applications", params={"tag": "remote"}).status_code == 422


def test_filtering_by_another_users_tag_finds_nothing(
    alice: TestClient, bob: TestClient, company: dict[str, Any]
) -> None:
    bobs = create_tag(bob, "remote")
    create_application(bob, create_company(bob, "Bob Corp")["id"], tag_ids=[bobs["id"]])
    create_application(alice, company["id"])

    assert alice.get("/applications", params={"tag": bobs["id"]}).json()["total"] == 0


def test_deleting_a_tag_detaches_it(alice: TestClient, company: dict[str, Any]) -> None:
    tag = create_tag(alice, "remote")
    created = create_application(alice, company["id"], tag_ids=[tag["id"]])

    assert alice.delete(f"/tags/{tag['id']}").status_code == 204

    assert names(alice.get(f"/applications/{created['id']}").json()) == []
    assert alice.get("/tags").json()["total"] == 0


def test_deleting_an_application_keeps_its_tags(alice: TestClient, company: dict[str, Any]) -> None:
    tag = create_tag(alice, "remote")
    created = create_application(alice, company["id"], tag_ids=[tag["id"]])

    assert alice.delete(f"/applications/{created['id']}").status_code == 204

    assert alice.get("/tags").json()["total"] == 1


def test_tags_require_authentication(client: TestClient) -> None:
    assert client.get("/tags").status_code == 401
    assert client.post("/tags", json={"name": "x"}).status_code == 401
    assert client.delete(f"/tags/{uuid.uuid4()}").status_code == 401
