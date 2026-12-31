"""
Application configuration loaded from environment variables / `.env`.

All secrets live in `.env` (never committed). New Day 2 settings:
  * EMBEDDING_MODEL  – local sentence-transformers model for semantic retrieval
  * CHUNK_MAX_CHARS  – max characters per retrieval chunk
  * CHUNK_OVERLAP    – overlapping characters between consecutive chunks
"""

import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application settings loaded from environment variables."""

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./legal_assistant.db").strip()
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]
    RAW_DATA_DIR: str = os.getenv("RAW_DATA_DIR", "data/raw").strip()

    # Day 2: embedding + chunking configuration.
    EMBEDDING_MODEL: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    ).strip()
    CHUNK_MAX_CHARS: int = int(os.getenv("CHUNK_MAX_CHARS", "1200").strip() or "1200")
    CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "150").strip() or "150")

    # Day 4: optional token-based authentication.
    # Disabled by default (AUTH_REQUIRED=false) so the app runs with no config.
    # When enabled, a bearer token is required on protected endpoints.
    AUTH_REQUIRED: bool = os.getenv("AUTH_REQUIRED", "false").strip().lower() in {
        "1", "true", "yes", "on",
    }
    AUTH_USERNAME: str = os.getenv("AUTH_USERNAME", "").strip()
    AUTH_PASSWORD: str = os.getenv("AUTH_PASSWORD", "").strip()
    AUTH_TOKEN: str = os.getenv("AUTH_TOKEN", "").strip()


settings = Settings()
