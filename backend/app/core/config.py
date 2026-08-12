from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration, loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "WolvStreet API"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    # Comma-separated list of allowed origins for CORS, e.g. "http://localhost:5173,https://wolvstreet.com"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174"

    # Database (fill in when you're ready to add persistence)
    DATABASE_URL: str = "sqlite:///./wolvstreet.db"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
