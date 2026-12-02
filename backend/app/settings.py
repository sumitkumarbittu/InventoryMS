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
    read_token: SecretStr | None = None
    write_token: SecretStr | None = None

    @model_validator(mode="after")
    def production_requires_secrets(self) -> "Settings":
        if self.environment == "production" and (
            self.database_url is None or self.secret_key is None
        ):
            raise ValueError("Production requires IMS_DATABASE_URL and IMS_SECRET_KEY")
        if self.environment == "production" and (
            self.read_token is None or self.write_token is None
            or self.read_token.get_secret_value() == self.write_token.get_secret_value()
        ):
            raise ValueError("Production requires distinct IMS_READ_TOKEN and IMS_WRITE_TOKEN")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
