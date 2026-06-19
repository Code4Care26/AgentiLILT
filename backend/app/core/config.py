from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = 'LILT Volunteer Platform API'
    database_url: str = 'postgresql+psycopg://lilt:lilt@localhost:5432/lilt'
    cors_origins: list[str] = Field(default_factory=lambda: ['http://localhost:5173'])

    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
