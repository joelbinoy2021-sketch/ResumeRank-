"""
Application configuration for ResumeRank.

Reads settings from environment variables (loaded from a local .env file
if python-dotenv is installed) with safe defaults for local development
and automatic hardening when deployed on Render / production.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent


def _normalize_database_url(raw_url: str) -> str:
    """SQLAlchemy 2.x requires 'postgresql://' instead of legacy 'postgres://'."""
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql://", 1)
    return raw_url


IS_PRODUCTION = (
    os.environ.get("FLASK_ENV", "").lower() == "production"
    or bool(os.environ.get("RENDER"))
)


class Config:
    """Base configuration shared across environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me-resumerank-secret")

    # Supports SQLite locally and PostgreSQL on Render/Railway via DATABASE_URL
    _default_db = f"sqlite:///{BASE_DIR / 'resumerank.db'}"
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(
        os.environ.get("DATABASE_URL", _default_db)
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Secure file upload settings
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", str(BASE_DIR / "uploads"))
    ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
    MAX_MB = int(os.environ.get("MAX_CONTENT_LENGTH_MB", "10"))
    MAX_CONTENT_LENGTH = MAX_MB * 1024 * 1024  # bytes

    # CSRF & Session cookie hardening
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_PRODUCTION

    # AI API configuration (kept strictly server-side, never sent to frontend JS)
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash").strip()


class TestConfig(Config):
    """Configuration used by automated tests."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
