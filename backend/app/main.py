"""Entry point for the API. Run with: uvicorn app.main:app --reload"""
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.db import engine

app = FastAPI(title=settings.app_name, version="0.1.0")


@app.get("/health")
def health():
    """Reports whether the API is up and can reach the database with pgvector enabled.

    Deploy platforms and monitoring tools call an endpoint like this to know
    whether the service is healthy.
    """
    try:
        with engine.connect() as conn:
            pgvector = conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "unreachable"},
        )
    return {"status": "ok", "database": "connected", "pgvector": pgvector or "missing"}
