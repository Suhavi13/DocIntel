"""Auth tests. Run with: pytest

These run against your local Docker database, using a random email each time.
"""
from tests.conftest import PASSWORD, new_email, register_and_login


def test_register_login_and_me(client):
    email = new_email()
    headers = register_and_login(client, email)
    r = client.get("/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["email"] == email
    assert "hashed_password" not in r.json()  # never leak the hash


def test_duplicate_email_rejected(client):
    email = new_email()
    register_and_login(client, email)
    r = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert r.status_code == 409


def test_wrong_password_rejected(client):
    email = new_email()
    register_and_login(client, email)
    r = client.post("/auth/login", data={"username": email, "password": "wrong-password"})
    assert r.status_code == 401


def test_short_password_rejected(client):
    r = client.post("/auth/register", json={"email": new_email(), "password": "short"})
    assert r.status_code == 422


def test_me_requires_valid_token(client):
    assert client.get("/auth/me").status_code == 401
    r = client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401
