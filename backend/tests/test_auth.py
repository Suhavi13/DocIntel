"""Auth tests. Run with: pytest

These run against your local Docker database, using a random email each time.
"""
import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PASSWORD = "correct-horse-battery"


def new_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


def register_and_login(email: str) -> str:
    assert client.post("/auth/register", json={"email": email, "password": PASSWORD}).status_code == 201
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_register_login_and_me():
    email = new_email()
    token = register_and_login(email)
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["email"] == email
    assert "hashed_password" not in r.json()  # never leak the hash


def test_duplicate_email_rejected():
    email = new_email()
    register_and_login(email)
    r = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert r.status_code == 409


def test_wrong_password_rejected():
    email = new_email()
    register_and_login(email)
    r = client.post("/auth/login", data={"username": email, "password": "wrong-password"})
    assert r.status_code == 401


def test_short_password_rejected():
    r = client.post("/auth/register", json={"email": new_email(), "password": "short"})
    assert r.status_code == 422


def test_me_requires_valid_token():
    assert client.get("/auth/me").status_code == 401
    r = client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401
