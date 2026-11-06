import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_company


def create_contact(client: TestClient, name: str = "Priya", **fields: Any) -> dict[str, Any]:
    response = client.post("/contacts", json={"name": name, **fields})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def names(client: TestClient, **params: Any) -> list[str]:
    response = client.get("/contacts", params=params)
    assert response.status_code == 200, response.text
    return [c["name"] for c in response.json()["items"]]


def test_create_contact(alice: TestClient) -> None:
    company = create_company(alice, "Acme")

    created = create_contact(
        alice,
        "  Priya Rao  ",
        company_id=company["id"],
        title="Recruiter",
        email="priya@example.com",
        linkedin_url="https://www.linkedin.com/in/priya",
        notes="Met at a meetup",
    )

    assert created["name"] == "Priya Rao"
    assert created["company"] == {"id": company["id"], "name": "Acme"}
    assert set(created) == {"id", "name", "company", "title", "email", "linkedin_url", "notes"}


def test_contact_without_company(alice: TestClient) -> None:
    created = create_contact(alice)

    assert created["company"] is None


@pytest.mark.parametrize(
    "fields",
    [
        {"name": "  "},
        {"name": "A", "email": "not-an-email"},
        {"name": "A", "linkedin_url": "javascript:alert(1)"},
        {"name": "A", "linkedin_url": "linkedin.com/in/a"},
        {"name": "A", "user_id": str(uuid.uuid4())},
        {},
    ],
)
def test_create_contact_validation(alice: TestClient, fields: dict[str, Any]) -> None:
    assert alice.post("/contacts", json=fields).status_code == 422


def test_list_is_sorted_searchable_filterable_and_paginated(alice: TestClient) -> None:
    acme = create_company(alice, "Acme")
    create_contact(alice, "bob", company_id=acme["id"], title="Hiring Manager")
    create_contact(alice, "Alice", email="alice@example.com")
    create_contact(alice, "Carol", company_id=acme["id"], title="Recruiter")

    assert names(alice) == ["Alice", "bob", "Carol"]
    assert names(alice, company_id=acme["id"]) == ["bob", "Carol"]
    assert names(alice, q="RECRUIT") == ["Carol"]
    assert names(alice, q="example.com") == ["Alice"]
    assert names(alice, q="car") == ["Carol"]
    assert names(alice, q="%") == []  # wildcards are literal
    assert names(alice, q="recruit", company_id=acme["id"]) == ["Carol"]
    page = alice.get("/contacts", params={"page": 2, "page_size": 2}).json()
    assert [c["name"] for c in page["items"]] == ["Carol"]
    assert page["total"] == 3


def test_update_contact(alice: TestClient) -> None:
    acme = create_company(alice, "Acme")
    globex = create_company(alice, "Globex")
    created = create_contact(alice, company_id=acme["id"], title="Recruiter")
    url = f"/contacts/{created['id']}"

    moved = alice.patch(url, json={"company_id": globex["id"], "title": None}).json()
    assert moved["company"] == {"id": globex["id"], "name": "Globex"}
    assert moved["title"] is None
    assert moved["name"] == "Priya"

    assert alice.patch(url, json={"company_id": None}).json()["company"] is None
    assert alice.patch(url, json={"name": None}).status_code == 422


def test_contact_cannot_use_another_users_company(alice: TestClient, bob: TestClient) -> None:
    bobs = create_company(bob, "Bob Corp")
    created = create_contact(alice)

    on_create = alice.post("/contacts", json={"name": "A", "company_id": bobs["id"]})
    on_update = alice.patch(f"/contacts/{created['id']}", json={"company_id": bobs["id"]})

    assert on_create.status_code == on_update.status_code == 422
    assert on_create.json() == {"detail": "Company not found"}


def test_other_users_contact_is_not_found(alice: TestClient, bob: TestClient) -> None:
    created = create_contact(alice)
    url = f"/contacts/{created['id']}"

    assert names(bob) == []
    assert bob.patch(url, json={"name": "x"}).status_code == 404
    assert bob.delete(url).status_code == 404
    assert names(alice) == ["Priya"]


def test_delete_contact(alice: TestClient) -> None:
    created = create_contact(alice)

    assert alice.delete(f"/contacts/{created['id']}").status_code == 204
    assert names(alice) == []
    assert alice.delete(f"/contacts/{created['id']}").status_code == 404


def test_deleting_a_company_keeps_its_contacts(alice: TestClient) -> None:
    company = create_company(alice, "Acme")
    create_contact(alice, company_id=company["id"])

    assert alice.delete(f"/companies/{company['id']}").status_code == 204

    contacts = alice.get("/contacts").json()["items"]
    assert [(c["name"], c["company"]) for c in contacts] == [("Priya", None)]


def test_contact_shows_renamed_company(alice: TestClient) -> None:
    company = create_company(alice, "Acme")
    create_contact(alice, company_id=company["id"])

    alice.patch(f"/companies/{company['id']}", json={"name": "Acme Labs"})

    assert alice.get("/contacts").json()["items"][0]["company"]["name"] == "Acme Labs"


def test_contacts_require_authentication(client: TestClient) -> None:
    contact_id = uuid.uuid4()

    assert client.get("/contacts").status_code == 401
    assert client.post("/contacts", json={"name": "A"}).status_code == 401
    assert client.patch(f"/contacts/{contact_id}", json={}).status_code == 401
    assert client.delete(f"/contacts/{contact_id}").status_code == 401
