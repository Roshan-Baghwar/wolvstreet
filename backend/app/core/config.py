from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration, loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True)

    APP_NAME: str = "WOLVSTREET API"
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"
    API_V1_PREFIX: str = "/api/v1"

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174"
    TRUSTED_HOSTS: str = ""  # Empty: host validation must be supplied by the proxy.
    LOG_LEVEL: Literal["INFO", "WARNING", "ERROR"] = "INFO"

    DATABASE_URL: str = Field(repr=False)

    JWT_SECRET_KEY: str = Field(repr=False)
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60 * 12, gt=0, le=1440)

    # Breached-password screening of new passwords (architecture D-21): the
    # keyless Pwned Passwords k-anonymity range API, fail-open. "disabled"
    # leaves only the local policy (tests, offline development).
    BREACHED_PASSWORD_CHECK: Literal["hibp", "disabled"] = "hibp"

    @model_validator(mode="after")
    def validate_deployment(self):
        if not self.JWT_SECRET_KEY.strip():
            raise ValueError("JWT_SECRET_KEY is required.")
        if self.ENVIRONMENT in {"staging", "production"}:
            if not self.DATABASE_URL.startswith("postgresql+psycopg://"):
                raise ValueError("Production/staging requires DATABASE_URL using postgresql+psycopg.")
            if len(self.JWT_SECRET_KEY.encode()) < 32 or len(set(self.JWT_SECRET_KEY)) < 12 or any(word in self.JWT_SECRET_KEY.lower() for word in ("changeme", "replace", "testsecret", "example", "local-development")):
                raise ValueError("Production/staging requires a randomly generated JWT_SECRET_KEY of at least 32 bytes.")
            if "CORS_ORIGINS" not in self.model_fields_set or not self.cors_origins_list:
                raise ValueError("Production/staging requires explicit CORS_ORIGINS.")
            for origin in self.cors_origins_list:
                parsed = urlsplit(origin)
                if parsed.scheme != "https" or not parsed.hostname or parsed.hostname in {"localhost", "127.0.0.1", "::1"} or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or "*" in origin:
                    raise ValueError("Production/staging CORS origins must be explicit HTTPS origins without paths or wildcards.")
            if "*" in self.trusted_hosts_list:
                raise ValueError("Do not configure an unrestricted trusted host in production/staging.")
        return self

    @property
    def trusted_hosts_list(self) -> list[str]:
        return [host.strip() for host in self.TRUSTED_HOSTS.split(",") if host.strip()]

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
