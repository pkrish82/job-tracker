from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root: backend/src/jobtrack/config.py -> parents[3]
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
DEFAULT_UPLOAD_DIR = ENV_FILE.parent / "var" / "uploads"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str = "postgresql+psycopg://jobtrack:jobtrack@localhost:5432/jobtrack"
    session_ttl_days: int = 14
    # Browsers treat http://localhost as secure, so this stays on in development too.
    cookie_secure: bool = True
    # Must stay outside any directory served over HTTP.
    upload_dir: Path = DEFAULT_UPLOAD_DIR
    max_upload_bytes: int = 10 * 1024 * 1024
    # Runs background jobs in this process; safe with several processes, just redundant.
    scheduler_enabled: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
