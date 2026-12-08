"""Database connection and session handling."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# A pool of connections to Postgres that the whole app shares.
engine = create_engine(settings.database_url, pool_pre_ping=True)

# A factory that hands out Sessions. A Session is one "conversation" with the database.
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Parent class for all our tables (models)."""


def get_db() -> Iterator[Session]:
    """FastAPI dependency: opens a session for one request and always closes it after."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
