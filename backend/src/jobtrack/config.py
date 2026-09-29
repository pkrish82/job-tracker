from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root: backend/src/jobtrack/config.py -> parents[3]
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str = "postgresql+psycopg://jobtrack:jobtrack@localhost:5432/jobtrack"
    session_ttl_days: int = 14
    # Browsers treat http://localhost as secure, so this stays on in development too.
    cookie_secure: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
