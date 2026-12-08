"""Shared test setup. pytest loads this file automatically, before any test.

Tests use their own database (docintel_test) and a temporary uploads folder,
so they never touch your real data, and a running worker can't interfere.
"""
import os
import tempfile
import uuid

import psycopg
from dotenv import dotenv_values

# These must be set BEFORE the app is imported, because settings are read at import.
_dev_url = os.environ.get("DATABASE_URL") or dotenv_values(".env").get(
    "DATABASE_URL", "postgresql+psycopg://docintel:docintel@localhost:5433/docintel"
)
_server_url, _dev_db = _dev_url.rsplit("/", 1)
TEST_DB = "docintel_test"
os.environ["DATABASE_URL"] = f"{_server_url}/{TEST_DB}"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="docintel-test-uploads-")
os.environ.setdefault("JWT_SECRET", "test-only-secret-not-for-production-use-0123456789")


def _prepare_test_database() -> None:
    """Creates the test database if needed, enables pgvector, and runs migrations."""
    plain = _server_url.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(f"{plain}/{_dev_db}", autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{TEST_DB}"')
    with psycopg.connect(f"{plain}/{TEST_DB}", autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")

    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")

    with psycopg.connect(f"{plain}/{TEST_DB}", autocommit=True) as conn:
        conn.execute("TRUNCATE users CASCADE")  # start every test run from empty


_prepare_test_database()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

PASSWORD = "correct-horse-battery"


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def new_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


def register_and_login(client: TestClient, email: str | None = None) -> dict:
    """Creates a user and returns the auth header for them."""
    email = email or new_email()
    r = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert r.status_code == 201
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_pdf(*pages: str) -> bytes:
    """A small but valid PDF with one page per string given (default: one page, "hello").
    Pass "" for a page with no text (like a scanned image page)."""
    pages = pages or ("hello",)
    n = len(pages)
    font_id = 3 + 2 * n
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n)).encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [" + kids + b"] /Count %d >>" % n,
    ]
    for i, text in enumerate(pages):
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content = (f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET" if text else "").encode()
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>" % (font_id, 4 + 2 * i)
        )
        objects.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)
