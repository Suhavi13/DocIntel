"""App settings, read from environment variables (or the .env file).

Keeping config out of the code means secrets like API keys never end up in Git,
and the same code can run locally, in tests, and in production.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "DocIntel"
    database_url: str = "postgresql+psycopg://docintel:docintel@localhost:5433/docintel"

    # Auth. jwt_secret has NO default on purpose: the app refuses to start without one,
    # so we can never accidentally ship a guessable secret.
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60

    # Uploads
    upload_dir: str = "uploads"      # where PDFs are stored on disk
    max_upload_mb: int = 25          # reject anything bigger

    # Background processing
    chunk_size: int = 1000           # characters per chunk
    chunk_overlap: int = 200         # characters shared between neighbouring chunks
    worker_poll_seconds: float = 2.0
    max_attempts: int = 3            # retries before a document is marked failed
    stuck_after_minutes: int = 10    # re-queue jobs whose worker died mid-way

    openai_api_key: str = ""  # used from Step 4 on


settings = Settings()
