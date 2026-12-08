"""Database connection.

The engine is a pool of connections to Postgres that the whole app shares.
"""
from sqlalchemy import create_engine

from app.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
