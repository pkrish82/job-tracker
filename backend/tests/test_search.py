from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from jobtrack.models import Event
from jobtrack.services.search import prefix_tsquery
from tests.helpers import create_application, create_company


def search(client: TestClient, q: str, **params: Any) -> list[str]:
    response = client.get("/applications", params={"q": q, **params})
    assert response.status_code == 200, response.text
    return [item["role_title"] for item in response.json()["items"]]


@pytest.fixture
def company(alice: TestClient) -> dict[str, Any]:
    return create_company(alice, "Globex", notes="Fintech in Lisbon")


def test_prefix_tsquery() -> None:
    assert prefix_tsquery("back eng") == "back:* & eng:*"
    assert prefix_tsquery("C++ dev!") == "C:* & dev:*"
    assert prefix_tsquery("' | & :* (") is None
    assert prefix_tsquery("") is None


def test_matches_role_title_company_name_and_company_notes(
    alice: TestClient, company: dict[str, Any]
) -> None:
    create_application(alice, company["id"], "Backend Engineer")

    assert search(alice, "backend") == ["Backend Engineer"]
    assert search(alice, "GLOBEX") == ["Backend Engineer"]
    assert search(alice, "lisbon") == ["Backend Engineer"]
    assert search(alice, "kubernetes") == []


def test_matches_timeline_summaries(alice: TestClient, company: dict[str, Any]) -> None:
    created = create_application(alice, company["id"], "Engineer")
    assert search(alice, "kubernetes") == []

    alice.post(
        f"/applications/{created['id']}/events",
        json={"kind": "note", "summary": "They run Kubernetes"},
    )
    assert search(alice, "kubernetes") == ["Engineer"]

    alice.post(
        f"/applications/{created['id']}/status",
        json={"to_status": "screening", "summary": "Spoke with Priya"},
    )
    assert search(alice, "priya") == ["Engineer"]


def test_stems_words_and_matches_prefixes(alice: TestClient, company: dict[str, Any]) -> None:
    create_application(alice, company["id"], "Backend Engineer")

    assert search(alice, "engineers") == ["Backend Engineer"]  # stemming
    assert search(alice, "engineering") == ["Backend Engineer"]
    assert search(alice, "back") == ["Backend Engineer"]  # prefix
    assert search(alice, "back eng") == ["Backend Engineer"]  # every word, any order
    assert search(alice, "eng back") == ["Backend Engineer"]
    assert search(alice, "backend designer") == []  # all words are required
    assert search(alice, "ackend") == []  # not a substring match


def test_vector_follows_edits(alice: TestClient, company: dict[str, Any]) -> None:
    other = create_company(alice, "Initech")
    created = create_application(alice, company["id"], "Engineer")

    alice.patch(f"/applications/{created['id']}", json={"role_title": "Designer"})
    assert search(alice, "engineer") == []
    assert search(alice, "designer") == ["Designer"]

    alice.patch(f"/applications/{created['id']}", json={"company_id": other["id"]})
    assert search(alice, "globex") == []
    assert search(alice, "initech") == ["Designer"]


def test_vector_follows_company_edits(alice: TestClient, company: dict[str, Any]) -> None:
    create_application(alice, company["id"], "Engineer")

    alice.patch(f"/companies/{company['id']}", json={"name": "Umbrella", "notes": "Biotech"})

    assert search(alice, "globex") == []
    assert search(alice, "lisbon") == []
    assert search(alice, "umbrella") == ["Engineer"]
    assert search(alice, "biotech") == ["Engineer"]


def test_vector_follows_event_edits_at_the_database_level(
    alice: TestClient, company: dict[str, Any], db: Session
) -> None:
    # No event edit endpoint exists yet; the trigger still has to cover it.
    created = create_application(alice, company["id"], "Engineer")
    alice.post(
        f"/applications/{created['id']}/events", json={"kind": "note", "summary": "Kubernetes"}
    )

    db.execute(update(Event).values(summary="Terraform"))

    assert search(alice, "kubernetes") == []
    assert search(alice, "terraform") == ["Engineer"]


def test_best_match_is_the_default_order_when_searching(
    alice: TestClient, company: dict[str, Any]
) -> None:
    mentions = create_application(alice, company["id"], "Designer")
    alice.post(
        f"/applications/{mentions['id']}/events",
        json={"kind": "note", "summary": "Python comes up a lot"},
    )
    create_application(alice, company["id"], "Python Engineer")

    # The title match outranks the timeline mention, and the sort can still be overridden.
    assert search(alice, "python") == ["Python Engineer", "Designer"]
    assert search(alice, "python", sort="relevance") == ["Python Engineer", "Designer"]
    assert search(alice, "python", sort="role_title") == ["Designer", "Python Engineer"]


def test_relevance_sort_without_search_is_accepted(
    alice: TestClient, company: dict[str, Any]
) -> None:
    create_application(alice, company["id"], "Engineer")

    response = alice.get("/applications", params={"sort": "relevance"})

    assert response.status_code == 200
    assert response.json()["total"] == 1


@pytest.mark.parametrize("q", ["'", "a & | b", "(", ":*", "!!!", "\\", "%", "o'reilly & <->"])
def test_punctuation_never_errors(alice: TestClient, company: dict[str, Any], q: str) -> None:
    create_application(alice, company["id"], "Engineer")

    assert alice.get("/applications", params={"q": q}).status_code == 200


def test_input_with_no_words_matches_nothing_but_blank_is_no_filter(
    alice: TestClient, company: dict[str, Any]
) -> None:
    create_application(alice, company["id"], "Engineer")

    assert search(alice, "!!!") == []
    assert search(alice, "   ") == ["Engineer"]


def test_stop_words_alone_match_nothing(alice: TestClient, company: dict[str, Any]) -> None:
    create_application(alice, company["id"], "Head of Engineering")

    assert search(alice, "the") == []
    assert search(alice, "the engineering") == ["Head of Engineering"]


def test_search_is_scoped_to_the_user(
    alice: TestClient, bob: TestClient, company: dict[str, Any]
) -> None:
    create_application(alice, company["id"], "Alice Engineer")
    create_application(bob, create_company(bob, "Globex")["id"], "Bob Engineer")

    response = alice.get("/applications", params={"q": "engineer"}).json()

    assert [item["role_title"] for item in response["items"]] == ["Alice Engineer"]
    assert response["total"] == 1


def test_search_combines_with_filters_and_counts(
    alice: TestClient, company: dict[str, Any]
) -> None:
    kept = create_application(alice, company["id"], "Engineer One")
    moved = create_application(alice, company["id"], "Engineer Two")
    alice.post(f"/applications/{moved['id']}/status", json={"to_status": "applied"})

    response = alice.get("/applications", params={"q": "engineer", "status": "saved"}).json()

    assert [item["id"] for item in response["items"]] == [kept["id"]]
    assert response["total"] == 1
