"""Upload and access-control tests."""
import uuid

from app.config import settings
from tests.conftest import make_pdf, register_and_login


def upload(client, headers, data: bytes, name: str = "report.pdf"):
    return client.post(
        "/documents", headers=headers, files={"file": (name, data, "application/pdf")}
    )


def test_upload_list_get_download_delete(client):
    headers = register_and_login(client)
    pdf = make_pdf(uuid.uuid4().hex)

    r = upload(client, headers, pdf)
    assert r.status_code == 201
    doc = r.json()
    assert doc["filename"] == "report.pdf"
    assert doc["status"] == "queued"
    assert "storage_key" not in doc and "owner_id" not in doc

    listed = client.get("/documents", headers=headers).json()
    assert [d["id"] for d in listed] == [doc["id"]]

    assert client.get(f"/documents/{doc['id']}", headers=headers).status_code == 200

    r = client.get(f"/documents/{doc['id']}/file", headers=headers)
    assert r.status_code == 200
    assert r.content == pdf

    assert client.delete(f"/documents/{doc['id']}", headers=headers).status_code == 204
    assert client.get(f"/documents/{doc['id']}", headers=headers).status_code == 404


def test_other_users_cannot_access_my_document(client):
    alice = register_and_login(client)
    bob = register_and_login(client)
    doc_id = upload(client, alice, make_pdf(uuid.uuid4().hex)).json()["id"]

    # Bob gets 404 for everything, as if the document doesn't exist.
    assert client.get(f"/documents/{doc_id}", headers=bob).status_code == 404
    assert client.get(f"/documents/{doc_id}/file", headers=bob).status_code == 404
    assert client.delete(f"/documents/{doc_id}", headers=bob).status_code == 404
    assert client.get("/documents", headers=bob).json() == []

    # And Alice still has it.
    assert client.get(f"/documents/{doc_id}", headers=alice).status_code == 200


def test_requires_login(client):
    assert client.get("/documents").status_code == 401
    r = client.post("/documents", files={"file": ("a.pdf", make_pdf(), "application/pdf")})
    assert r.status_code == 401


def test_rejects_non_pdf_even_if_named_pdf(client):
    headers = register_and_login(client)
    r = upload(client, headers, b"MZ this is actually an .exe", name="totally-a-pdf.pdf")
    assert r.status_code == 415


def test_rejects_too_large(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    headers = register_and_login(client)
    big = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 1)
    assert upload(client, headers, big).status_code == 413


def test_duplicate_upload_rejected(client):
    headers = register_and_login(client)
    pdf = make_pdf(uuid.uuid4().hex)
    first = upload(client, headers, pdf).json()
    r = upload(client, headers, pdf)
    assert r.status_code == 409
    assert r.json()["detail"]["document_id"] == first["id"]


def test_filename_cannot_escape_upload_folder(client):
    headers = register_and_login(client)
    r = upload(client, headers, make_pdf(uuid.uuid4().hex), name="../../evil.pdf")
    assert r.status_code == 201
    assert r.json()["filename"] == "evil.pdf"
