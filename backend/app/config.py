from functools import lru_cache
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    APP_NAME: str = "Twiggy Genie API"
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str = "sqlite:///./twiggy_genie.db"
    SEED_DIR: str = str(Path(__file__).resolve().parents[2] / "data" / "seed")
    TOKEN_BYTES: int = 32
    DEBUG: bool = False
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    MCP_SERVER_URL: str = f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    AUTO_MIGRATE_ON_STARTUP: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
