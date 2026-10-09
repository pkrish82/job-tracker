from typing import Any

from fastapi.testclient import TestClient


def create_company(client: TestClient, name: str = "Acme", **fields: Any) -> dict[str, Any]:
    response = client.post("/companies", json={"name": name, **fields})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def create_application(
    client: TestClient, company_id: str, role_title: str = "Backend Engineer", **fields: Any
) -> dict[str, Any]:
    response = client.post(
        "/applications", json={"company_id": company_id, "role_title": role_title, **fields}
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body
