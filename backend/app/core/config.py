from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    EARTHDATA_USERNAME: str = ""
    EARTHDATA_PASSWORD: str = ""
    EARTHDATA_TOKEN: str = ""
    GEMINI_API_KEY: str = ""
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    FRONTEND_ORIGIN: str = "http://localhost:5173"
    MAX_AOI_KM2: float = 2500.0
    DATA_CACHE_DIR: str = "./data_cache"
    DATABASE_URL: str = "sqlite:///./nisar_jobs.db"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
