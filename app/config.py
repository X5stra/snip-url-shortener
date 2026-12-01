"""Runtime settings, read from the environment."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for one running Snip process."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./snip.db"
    code_length: int = Field(default=7, ge=3, le=32)


@lru_cache
def get_settings() -> Settings:
    """Return the process settings. Cached so the engine and tests share one object."""
    return Settings()
