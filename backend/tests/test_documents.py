import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from jobtrack import storage
from jobtrack.config import get_settings
from jobtrack.models import Document
from jobtrack.services.documents import clean_filename
from tests.helpers import create_application, create_company

CONTENT = b"%PDF-1.7 resume"


def upload(
    client: TestClient,
    filename: str = "resume.pdf",
    content: bytes = CONTENT,
    kind: str = "resume",
    application_id: str | None = None,
) -> Any:
    data = {"kind": kind}
    if application_id:
        data["application_id"] = application_id
    return client.post("/documents", data=data, files={"file": (filename, content)})


def stored_files(upload_dir: Path) -> list[Path]:
    return sorted(upload_dir.iterdir()) if upload_dir.exists() else []


@pytest.fixture
def application(alice: TestClient) -> dict[str, Any]:
    return create_application(alice, create_company(alice, "Acme")["id"], "Engineer")


def test_upload_and_download(alice: TestClient, upload_dir: Path) -> None:
    response = upload(alice)

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "resume.pdf"
    assert body["kind"] == "resume"
    assert body["application"] is None
    assert set(body) == {"id", "application", "kind", "filename", "created_at"}  # no storage key

    download = alice.get(f"/documents/{body['id']}/download")
    assert download.status_code == 200
    assert download.content == CONTENT
    assert download.headers["content-type"] == "application/octet-stream"
    assert download.headers["x-content-type-options"] == "nosniff"
    assert download.headers["content-disposition"].startswith("attachment")
    assert "resume.pdf" in download.headers["content-disposition"]
    assert len(stored_files(upload_dir)) == 1


def test_uploaded_filename_never_reaches_the_disk(alice: TestClient, upload_dir: Path) -> None:
    response = upload(alice, filename="../../evil.pdf")

    assert response.status_code == 201
    assert response.json()["filename"] == "evil.pdf"
    [stored] = stored_files(upload_dir)
    assert len(stored.name) == 32
    assert "evil" not in stored.name
    assert not (upload_dir.parent / "evil.pdf").exists()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("resume.pdf", "resume.pdf"),
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("..\\..\\windows\\evil.pdf", "evil.pdf"),
        ("C:\\Users\\me\\cv.docx", "cv.docx"),
        ("re\r\nsume\x00.pdf", "resume.pdf"),
        ("  spaced name.pdf  ", "spaced name.pdf"),
        ("résumé 2026.pdf", "résumé 2026.pdf"),
        ("..", ""),
        ("", ""),
        (None, ""),
    ],
)
def test_clean_filename(raw: str | None, expected: str) -> None:
    assert clean_filename(raw) == expected


def test_clean_filename_limits_length_and_keeps_extension() -> None:
    cleaned = clean_filename("a" * 400 + ".pdf")

    assert len(cleaned) == 255
    assert cleaned.endswith(".pdf")


def test_download_handles_awkward_filenames(alice: TestClient) -> None:
    created = upload(alice, filename='my "résumé"; final.pdf').json()

    download = alice.get(f"/documents/{created['id']}/download")

    assert download.status_code == 200
    assert "\n" not in download.headers["content-disposition"]
    assert download.content == CONTENT


@pytest.mark.parametrize(
    "filename", ["virus.exe", "page.html", "image.svg", "script.pdf.js", "noext"]
)
def test_rejects_disallowed_types(alice: TestClient, upload_dir: Path, filename: str) -> None:
    response = upload(alice, filename=filename)

    assert response.status_code == 422
    assert "File type not allowed" in response.json()["detail"]
    assert stored_files(upload_dir) == []


def test_extension_check_ignores_case(alice: TestClient) -> None:
    assert upload(alice, filename="RESUME.PDF").status_code == 201


def test_rejects_empty_file_and_leaves_nothing(alice: TestClient, upload_dir: Path) -> None:
    response = upload(alice, content=b"")

    assert response.status_code == 422
    assert response.json() == {"detail": "File is empty"}
    assert stored_files(upload_dir) == []


def test_rejects_too_large_file_and_leaves_nothing(
    alice: TestClient, upload_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_bytes", 1024 * 1024)

    too_big = upload(alice, content=b"x" * (1024 * 1024 + 1))
    exactly = upload(alice, content=b"x" * (1024 * 1024))

    assert too_big.status_code == 413
    assert too_big.json() == {"detail": "File is larger than the 1 MB limit"}
    assert exactly.status_code == 201
    assert len(stored_files(upload_dir)) == 1


def test_upload_validation(alice: TestClient, upload_dir: Path) -> None:
    assert upload(alice, kind="diary").status_code == 422
    assert alice.post("/documents", data={"kind": "resume"}).status_code == 422
    assert alice.post("/documents", files={"file": ("a.pdf", CONTENT)}).status_code == 422
    assert upload(alice, application_id="not-a-uuid").status_code == 422
    assert stored_files(upload_dir) == []


def test_attach_to_application(alice: TestClient, application: dict[str, Any]) -> None:
    response = upload(alice, application_id=application["id"])

    assert response.status_code == 201
    assert response.json()["application"] == {"id": application["id"], "role_title": "Engineer"}


def test_cannot_attach_to_another_users_application(
    alice: TestClient, bob: TestClient, upload_dir: Path, application: dict[str, Any]
) -> None:
    for app_id in (application["id"], str(uuid.uuid4())):
        response = upload(bob, application_id=app_id)
        assert response.status_code == 422
        assert response.json() == {"detail": "Application not found"}
    assert stored_files(upload_dir) == []


def test_list_filters_and_pagination(alice: TestClient, application: dict[str, Any]) -> None:
    upload(alice, filename="library.pdf")
    upload(alice, filename="cover.docx", kind="cover_letter", application_id=application["id"])
    upload(alice, filename="cv.pdf", application_id=application["id"])

    def names(**params: Any) -> set[str]:
        body = alice.get("/documents", params=params).json()
        assert body["total"] == len(body["items"])
        return {d["filename"] for d in body["items"]}

    assert names() == {"library.pdf", "cover.docx", "cv.pdf"}
    assert names(application_id=application["id"]) == {"cover.docx", "cv.pdf"}
    assert names(kind="cover_letter") == {"cover.docx"}
    assert names(kind="resume", application_id=application["id"]) == {"cv.pdf"}

    page = alice.get("/documents", params={"page": 2, "page_size": 2}).json()
    assert len(page["items"]) == 1
    assert page["total"] == 3


def test_delete_removes_row_and_file(alice: TestClient, upload_dir: Path) -> None:
    created = upload(alice).json()

    assert alice.delete(f"/documents/{created['id']}").status_code == 204

    assert stored_files(upload_dir) == []
    assert alice.get(f"/documents/{created['id']}/download").status_code == 404
    assert alice.delete(f"/documents/{created['id']}").status_code == 404


def test_other_users_document_is_not_found(
    alice: TestClient, bob: TestClient, upload_dir: Path
) -> None:
    created = upload(alice).json()
    url = f"/documents/{created['id']}"

    assert bob.get("/documents").json()["total"] == 0
    assert bob.get(f"{url}/download").status_code == 404
    assert bob.delete(url).status_code == 404
    # Indistinguishable from a document that does not exist.
    missing = bob.get(f"/documents/{uuid.uuid4()}/download")
    assert bob.get(f"{url}/download").json() == missing.json()
    assert len(stored_files(upload_dir)) == 1
    assert alice.get(f"{url}/download").content == CONTENT


def test_deleting_application_moves_documents_to_the_library(
    alice: TestClient, application: dict[str, Any], upload_dir: Path
) -> None:
    created = upload(alice, application_id=application["id"]).json()

    assert alice.delete(f"/applications/{application['id']}").status_code == 204

    [listed] = alice.get("/documents").json()["items"]
    assert listed["id"] == created["id"]
    assert listed["application"] is None
    assert alice.get(f"/documents/{created['id']}/download").content == CONTENT
    assert len(stored_files(upload_dir)) == 1


def test_missing_file_is_a_404_not_a_crash(alice: TestClient, upload_dir: Path) -> None:
    created = upload(alice).json()
    stored_files(upload_dir)[0].unlink()

    response = alice.get(f"/documents/{created['id']}/download")

    assert response.status_code == 404
    assert alice.delete(f"/documents/{created['id']}").status_code == 204


def test_failed_commit_removes_the_stored_file(
    alice: TestClient, db: Session, upload_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> None:
        raise IntegrityError("INSERT", {}, Exception("boom"))

    monkeypatch.setattr(db, "commit", fail)

    with pytest.raises(IntegrityError):
        upload(alice)

    assert stored_files(upload_dir) == []


def test_storage_key_cannot_escape_the_upload_dir() -> None:
    for key in ("../../evil", "a" * 31, "A" * 32, "a" * 32 + "\n"):
        with pytest.raises(ValueError, match="Invalid storage key"):
            storage.path_for(key)


def test_rows_store_generated_keys(alice: TestClient, db: Session) -> None:
    upload(alice, filename="../x.pdf")

    document = db.scalars(select(Document)).one()

    assert document.filename == "x.pdf"
    assert "x.pdf" not in document.storage_path


def test_documents_require_authentication(client: TestClient, upload_dir: Path) -> None:
    document_id = uuid.uuid4()

    assert upload(client).status_code == 401
    assert client.get("/documents").status_code == 401
    assert client.get(f"/documents/{document_id}/download").status_code == 401
    assert client.delete(f"/documents/{document_id}").status_code == 401
    assert stored_files(upload_dir) == []
