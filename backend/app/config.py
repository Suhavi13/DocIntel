"""App settings, read from environment variables (or the .env file).

Keeping config out of the code means secrets like API keys never end up in Git,
and the same code can run locally, in tests, and in production.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "DocIntel"
    database_url: str = "postgresql+psycopg://docintel:docintel@localhost:5432/docintel"
    openai_api_key: str = ""  # used from Step 4 on


settings = Settings()
