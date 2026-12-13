"""Validated server settings. Legacy .env is deliberately not loaded."""
from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="IMS_", extra="forbid")

    environment: Literal["development", "test", "production"] = "development"
    database_url: SecretStr | None = None
    runtime_database_url: SecretStr | None = None
    secret_key: SecretStr | None = None
    demo_signup: bool = False
    read_token: SecretStr | None = None
    write_token: SecretStr | None = None

    @model_validator(mode="after")
    def production_requires_secrets(self) -> "Settings":
        if self.environment == "production" and (
            self.runtime_database_url is None or self.secret_key is None
        ):
            raise ValueError(
                "Production requires IMS_RUNTIME_DATABASE_URL and IMS_SECRET_KEY; "
                "IMS_DATABASE_URL and IMS_SECRET_KEY alone are insufficient"
            )
        if self.environment == "production" and (
            self.read_token is not None or self.write_token is not None
        ):
            raise ValueError("Shared IMS_READ_TOKEN and IMS_WRITE_TOKEN are forbidden in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
