from functools import lru_cache

from pydantic import AnyUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "LILT Volunteers API"
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    public_base_url: AnyUrl | str = "http://localhost:5173"

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/lilt_volunteers"
    )

    jwt_secret_key: str = "change-this-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60 * 8

    invitation_token_secret: str = "change-this-in-production-too"
    invitation_token_salt: str = "volunteer-invitation"
    invitation_token_ttl_hours: int = 24 * 7

    whatsapp_phone_number_id: str = "no-number"
    whatsapp_access_token: str = "no-token"

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 465
    smtp_username: str = ""
    smtp_app_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "LILT Volunteers"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
