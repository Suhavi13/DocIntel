"""Tests for text extraction, chunking and the background worker."""
import uuid

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Chunk, Document
from app.processing import chunk_pages, split_text
from app.worker import claim_next, process_document
from tests.conftest import make_pdf, register_and_login

# ---------- chunking (pure functions, no database) ----------


def test_short_text_is_one_chunk():
    assert split_text("Just one sentence.", size=100, overlap=20) == ["Just one sentence."]


def test_long_text_splits_with_size_limit_and_overlap():
    text = " ".join(f"Sentence number {i} is here." for i in range(100))
    chunks = split_text(text, size=200, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)
    # Neighbouring chunks share some text (the overlap).
    assert any(word in chunks[1] for word in chunks[0].split()[-3:])
    # Nothing is lost: every sentence appears in some chunk.
    assert all(any(f"number {i} " in c for c in chunks) for i in range(100))


def test_chunks_never_cross_pages():
    chunks = chunk_pages(["Page one text.", "", "Page three text."], size=100, overlap=10)
    assert [(c.page_number, c.text) for c in chunks] == [
        (1, "Page one text."),
        (3, "Page three text."),
    ]


# ---------- worker (uses the test database) ----------


def upload(client, headers, pdf: bytes) -> str:
    r = client.post("/documents", headers=headers, files={"file": ("a.pdf", pdf, "application/pdf")})
    assert r.status_code == 201
    return r.json()["id"]


def process(doc_id: str) -> None:
    with SessionLocal() as db:
        process_document(db, db.get(Document, uuid.UUID(doc_id)))


def test_worker_extracts_pages_and_chunks(client):
    headers = register_and_login(client)
    doc_id = upload(client, headers, make_pdf("Alpha page.", "Beta page.", uuid.uuid4().hex))
    process(doc_id)

    doc = client.get(f"/documents/{doc_id}", headers=headers).json()
    assert doc["status"] == "ready"
    assert doc["page_count"] == 3

    chunks = client.get(f"/documents/{doc_id}/chunks", headers=headers).json()
    assert [c["page_number"] for c in chunks] == [1, 2, 3]
    assert "Alpha page." in chunks[0]["text"]


def test_pdf_without_text_fails_with_clear_message(client):
    headers = register_and_login(client)
    doc_id = upload(client, headers, make_pdf(""))
    process(doc_id)
    doc = client.get(f"/documents/{doc_id}", headers=headers).json()
    assert doc["status"] == "failed"
    assert "No text found" in doc["error"]


def test_corrupt_pdf_fails_and_can_be_reprocessed(client):
    headers = register_and_login(client)
    doc_id = upload(client, headers, b"%PDF-1.4\nthis is not really a pdf " + uuid.uuid4().bytes)
    process(doc_id)
    doc = client.get(f"/documents/{doc_id}", headers=headers).json()
    assert doc["status"] == "failed"

    r = client.post(f"/documents/{doc_id}/reprocess", headers=headers)
    assert r.status_code == 200
    assert r.json()["status"] == "queued"


def test_reprocessing_does_not_duplicate_chunks(client):
    headers = register_and_login(client)
    doc_id = upload(client, headers, make_pdf(uuid.uuid4().hex))
    process(doc_id)
    process(doc_id)  # e.g. a retry after a crash
    with SessionLocal() as db:
        count = len(db.scalars(select(Chunk).where(Chunk.document_id == uuid.UUID(doc_id))).all())
    assert count == 1


def test_two_workers_never_claim_the_same_document(client):
    headers = register_and_login(client)
    upload(client, headers, make_pdf(uuid.uuid4().hex))
    upload(client, headers, make_pdf(uuid.uuid4().hex))

    # Two separate sessions = two workers running at the same moment.
    with SessionLocal() as db1, SessionLocal() as db2:
        # Worker 1 has locked a row and is mid-claim (transaction still open)...
        locked = db1.scalar(
            select(Document)
            .where(Document.status == "queued")
            .order_by(Document.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        # ...so worker 2 must skip it and take a different one instead of waiting.
        second = claim_next(db2)
        assert locked is not None and second is not None
        assert locked.id != second.id
        assert second.status == "processing"
        db1.rollback()
