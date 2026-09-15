from functools import lru_cache
from pathlib import Path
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

    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = Field(default="", repr=False)
    RAZORPAY_WEBHOOK_SECRET: str = Field(default="", repr=False)

    CONSENT_STORAGE_ROOT: str = "storage/consents"
    CONSENT_QUARANTINE_ROOT: str = "storage/consent-quarantine"
    MAX_CONSENT_UPLOAD_BYTES: int = Field(default=10 * 1024 * 1024, gt=0, le=50 * 1024 * 1024)
    MAX_CONSENT_PDF_PAGES: int = Field(default=200, gt=0, le=2000)
    MAX_CONSENT_PDF_OBJECTS: int = Field(default=20_000, gt=100, le=100_000)
    MAX_CONSENT_PDF_TRAVERSAL_DEPTH: int = Field(default=64, gt=5, le=200)
    CONSENT_MALWARE_SCANNER_MODE: Literal["clamav", "structural_only", "test_fake"] = "structural_only"
    CLAMAV_HOST: str = ""
    CLAMAV_PORT: int = Field(default=3310, gt=0, le=65535)
    CLAMAV_CONNECT_TIMEOUT_SECONDS: float = Field(default=3.0, gt=0, le=30)
    CLAMAV_READ_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0, le=120)

    @model_validator(mode="after")
    def validate_deployment(self):
        if not self.JWT_SECRET_KEY.strip():
            raise ValueError("JWT_SECRET_KEY is required.")
        if self.CONSENT_MALWARE_SCANNER_MODE == "test_fake" and self.ENVIRONMENT != "test":
            raise ValueError("The deterministic consent scanner is available only in test environments.")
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
            if not Path(self.CONSENT_STORAGE_ROOT).is_absolute():
                raise ValueError("Production/staging requires an absolute persistent CONSENT_STORAGE_ROOT.")
            if not Path(self.CONSENT_QUARANTINE_ROOT).is_absolute():
                raise ValueError("Production/staging requires an absolute private CONSENT_QUARANTINE_ROOT.")
            if Path(self.CONSENT_STORAGE_ROOT).resolve() == Path(self.CONSENT_QUARANTINE_ROOT).resolve():
                raise ValueError("Consent quarantine and trusted storage roots must be different.")
            if self.CONSENT_MALWARE_SCANNER_MODE != "clamav" or not self.CLAMAV_HOST.strip():
                raise ValueError("Production/staging requires the ClamAV consent scanner and an explicit CLAMAV_HOST.")
            keys = (self.RAZORPAY_KEY_ID, self.RAZORPAY_KEY_SECRET, self.RAZORPAY_WEBHOOK_SECRET)
            if any(keys) and not all(keys):
                raise ValueError("Configure all three Razorpay credentials, or leave all empty for manual-only operation.")
            if any(keys) and self.ENVIRONMENT == "production" and not self.RAZORPAY_KEY_ID.startswith("rzp_live_"):
                raise ValueError("Production Razorpay configuration requires a live-mode key ID.")
            if "*" in self.trusted_hosts_list:
                raise ValueError("Do not configure an unrestricted trusted host in production/staging.")
        return self

    @property
    def trusted_hosts_list(self) -> list[str]:
        return [host.strip() for host in self.TRUSTED_HOSTS.split(",") if host.strip()]

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def consent_storage_path(self) -> Path:
        root = Path(self.CONSENT_STORAGE_ROOT)
        if not root.is_absolute():
            root = Path(__file__).resolve().parents[2] / root
        return root.resolve()

    @property
    def consent_quarantine_path(self) -> Path:
        root = Path(self.CONSENT_QUARANTINE_ROOT)
        if not root.is_absolute():
            root = Path(__file__).resolve().parents[2] / root
        return root.resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
