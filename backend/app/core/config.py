"""Application configuration driven strictly by environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "backend" / "data" / "mobility.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Inclusive Urban Mobility AI"
    app_version: str = "1.0.0"
    city_name: str = "Chhatrapati Sambhajinagar"
    state_name: str = "Maharashtra, India"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Gemini AI (server-side only; never exposed to frontend)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_database_url(self) -> str:
        """Resolve relative sqlite paths against project root for consistent CLI/server runs."""
        url = self.database_url
        if url.startswith("sqlite:///./"):
            rel = url.replace("sqlite:///./", "", 1)
            abs_path = (PROJECT_ROOT / rel).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path.as_posix()}"
        if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
            path_part = url.replace("sqlite:///", "", 1)
            Path(path_part).parent.mkdir(parents=True, exist_ok=True)
        return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
