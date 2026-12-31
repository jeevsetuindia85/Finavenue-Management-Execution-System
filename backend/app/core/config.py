from pydantic_settings import BaseSettings
from typing import Optional
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
import os

_backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
_default_db_file = os.path.join(_backend_dir, "mes.db").replace("\\", "/")
_default_db_url = f"sqlite+aiosqlite:///{_default_db_file}"
_default_upload_dir = os.path.join(_backend_dir, "uploads")

def _normalize_db_url(raw_url: str) -> str:
    if raw_url.startswith("postgres://"):
        raw_url = raw_url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif raw_url.startswith("postgresql://") and "+asyncpg" not in raw_url:
        raw_url = raw_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if raw_url.startswith("postgresql+asyncpg://"):
        parsed = urlparse(raw_url)
        qs = parse_qs(parsed.query, keep_blank_values=True)
        # asyncpg expects `ssl=require` rather than libpq `sslmode`/`channel_binding`
        sslmode = qs.pop("sslmode", None)
        qs.pop("channel_binding", None)
        if sslmode and "ssl" not in qs:
            val = sslmode[0]
            if val in ("require", "verify-ca", "verify-full"):
                qs["ssl"] = ["require"]
        clean_query = urlencode([(k, v) for k, vals in qs.items() for v in vals])
        raw_url = urlunparse(parsed._replace(query=clean_query))
    return raw_url

class Settings(BaseSettings):
    APP_NAME: str = "Management Execution System"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    
    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "execflow-enterprise-production-jwt-key-32chars-min-secure")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8  # 8 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Database (Supports persistent PostgreSQL via DATABASE_URL env var or local SQLite fallback)
    DATABASE_URL: str = _normalize_db_url(os.getenv("DATABASE_URL", _default_db_url))
    
    # Google OAuth (placeholders – set in .env)
    GOOGLE_CLIENT_ID: Optional[str] = os.getenv("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET: Optional[str] = os.getenv("GOOGLE_CLIENT_SECRET")
    GOOGLE_REDIRECT_URI: str = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/v1/calendar/oauth/callback")
    
    # CORS
    CORS_ORIGINS: list = [
        "http://localhost:5173", 
        "http://localhost:3000", 
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ]
    
    # File uploads
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", _default_upload_dir)
    MAX_UPLOAD_SIZE_MB: int = 10
    
    # Email (SMTP – configure on Render for real email notifications)
    SMTP_HOST: Optional[str] = os.getenv("SMTP_HOST")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: Optional[str] = os.getenv("SMTP_USER")
    SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD")
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", os.getenv("SMTP_USER", "noreply@mes.local"))
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
