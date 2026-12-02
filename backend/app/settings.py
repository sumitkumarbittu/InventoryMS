"""Validated server settings. Legacy .env is deliberately not loaded."""
from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="IMS_", extra="forbid")

    environment: Literal["development", "test", "production"] = "development"
    database_url: SecretStr | None = None
    secret_key: SecretStr | None = None

    @model_validator(mode="after")
    def production_requires_secrets(self) -> "Settings":
        if self.environment == "production" and (
            self.database_url is None or self.secret_key is None
        ):
            raise ValueError("Production requires IMS_DATABASE_URL and IMS_SECRET_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
