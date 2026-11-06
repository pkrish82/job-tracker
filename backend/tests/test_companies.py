import pytest
from fastapi.testclient import TestClient

from tests.helpers import create_application, create_company


def test_create_company(alice: TestClient) -> None:
    response = alice.post(
        "/companies", json={"name": "  Acme  ", "website": "https://acme.test", "notes": "hi"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Acme"
    assert body["website"] == "https://acme.test"
    assert set(body) == {"id", "name", "website", "notes", "created_at"}


def test_create_company_rejects_blank_name_and_unknown_fields(alice: TestClient) -> None:
    assert alice.post("/companies", json={"name": "   "}).status_code == 422
    assert alice.post("/companies", json={"name": "A", "user_id": "x"}).status_code == 422


@pytest.mark.parametrize(
    "website",
    ["javascript:alert(1)", "JAVASCRIPT:alert(1)", "acme.com", "ftp://acme.com", "http://a b"],
)
def test_website_must_be_http_or_https(alice: TestClient, website: str) -> None:
    company = create_company(alice, "Acme")

    assert alice.post("/companies", json={"name": "B", "website": website}).status_code == 422
    assert alice.patch(f"/companies/{company['id']}", json={"website": website}).status_code == 422


@pytest.mark.parametrize(
    "website", ["https://acme.com", "http://acme.com/jobs?a=1", "HTTPS://acme.com"]
)
def test_website_accepts_http_and_https(alice: TestClient, website: str) -> None:
    assert create_company(alice, "Acme", website=website)["website"] == website


def test_website_can_be_cleared(alice: TestClient) -> None:
    company = create_company(alice, "Acme", website="https://acme.com")

    response = alice.patch(f"/companies/{company['id']}", json={"website": None})

    assert response.json()["website"] is None


def test_duplicate_company_name_conflicts(alice: TestClient) -> None:
    create_company(alice, "Acme")

    assert alice.post("/companies", json={"name": "Acme"}).status_code == 409


def test_two_users_can_both_track_the_same_company(alice: TestClient, bob: TestClient) -> None:
    create_company(alice, "Acme")

    assert bob.post("/companies", json={"name": "Acme"}).status_code == 201


def test_list_companies_is_scoped_searchable_and_paginated(
    alice: TestClient, bob: TestClient
) -> None:
    for name in ("Beta", "acme", "Gamma", "Acme Labs"):
        create_company(alice, name)
    create_company(bob, "Acme Bob")

    everything = alice.get("/companies").json()
    assert [c["name"] for c in everything["items"]] == ["acme", "Acme Labs", "Beta", "Gamma"]
    assert everything["total"] == 4

    search = alice.get("/companies", params={"q": "ACME"}).json()
    assert [c["name"] for c in search["items"]] == ["acme", "Acme Labs"]

    page_2 = alice.get("/companies", params={"page": 2, "page_size": 3}).json()
    assert [c["name"] for c in page_2["items"]] == ["Gamma"]
    assert (page_2["total"], page_2["page"], page_2["page_size"]) == (4, 2, 3)


def test_search_treats_wildcards_literally(alice: TestClient) -> None:
    create_company(alice, "100% Remote")
    create_company(alice, "Other")

    names = [c["name"] for c in alice.get("/companies", params={"q": "%"}).json()["items"]]

    assert names == ["100% Remote"]


def test_update_company(alice: TestClient) -> None:
    company = create_company(alice, "Acme")

    response = alice.patch(f"/companies/{company['id']}", json={"notes": "Great team"})

    assert response.status_code == 200
    assert response.json()["notes"] == "Great team"
    assert response.json()["name"] == "Acme"


def test_update_company_rejects_null_name_and_duplicate(alice: TestClient) -> None:
    create_company(alice, "Taken")
    company = create_company(alice, "Acme")

    assert alice.patch(f"/companies/{company['id']}", json={"name": None}).status_code == 422
    assert alice.patch(f"/companies/{company['id']}", json={"name": "Taken"}).status_code == 409
    # Renaming to its own current name is not a conflict.
    assert alice.patch(f"/companies/{company['id']}", json={"name": "Acme"}).status_code == 200


def test_delete_company(alice: TestClient) -> None:
    company = create_company(alice)

    assert alice.delete(f"/companies/{company['id']}").status_code == 204
    assert alice.get("/companies").json()["total"] == 0


def test_delete_company_with_applications_conflicts(alice: TestClient) -> None:
    company = create_company(alice)
    create_application(alice, company["id"])

    assert alice.delete(f"/companies/{company['id']}").status_code == 409


def test_other_users_company_is_not_found(alice: TestClient, bob: TestClient) -> None:
    company = create_company(alice)

    assert bob.patch(f"/companies/{company['id']}", json={"notes": "x"}).status_code == 404
    assert bob.delete(f"/companies/{company['id']}").status_code == 404
    assert alice.get("/companies").json()["items"][0]["notes"] is None


def test_companies_require_authentication(client: TestClient) -> None:
    assert client.get("/companies").status_code == 401
    assert client.post("/companies", json={"name": "Acme"}).status_code == 401
