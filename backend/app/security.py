"""Password hashing and JWT tokens."""
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.config import settings

# Argon2: a modern hashing algorithm designed to be slow, so stolen hashes are
# very expensive to brute-force. Each hash includes a random salt automatically.
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: uuid.UUID) -> str:
    """A signed token that says "this is user X" until it expires.

    The server signs it with JWT_SECRET; if anyone edits the token, the
    signature no longer matches and we reject it.
    """
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),  # "subject": who the token is about
        "iat": now,           # issued at
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> uuid.UUID | None:
    """Returns the user id inside a valid token, or None if it's invalid or expired."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None
