"""
Core configuration — all settings from environment variables.
Copy .env.example to .env and fill in values before running.
"""

from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "SportAI Suite Enterprise"
    APP_VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"  # development | staging | production
    DEBUG: bool = False

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://sportai:password@localhost:5432/sportai"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20

    # ── Auth / JWT ────────────────────────────────────────────────────────────
    SECRET_KEY: str = "change-this-in-production-use-256-bit-random"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ── CORS ──────────────────────────────────────────────────────────────────
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "https://sportai.nxsnationalcomplex.com",
        "https://nxsnationalcomplex.com",
    ]

    # ── Anthropic (Claude AI) ─────────────────────────────────────────────────
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-sonnet-4-20250514"
    CLAUDE_MAX_TOKENS: int = 2000

    # ── Stripe ───────────────────────────────────────────────────────────────
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""

    # ── Email (SendGrid) ──────────────────────────────────────────────────────
    SENDGRID_API_KEY: str = ""
    FROM_EMAIL: str = "noreply@nxsnationalcomplex.com"

    # ── SMS (Twilio) ──────────────────────────────────────────────────────────
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""

    # ── Redis (caching + WebSocket pubsub) ────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379"

    # ── Facility constants (ISG April 2026) ───────────────────────────────────
    LARGE_DOME_SQFT: int = 171700
    LARGE_DOME_DIMENSIONS: str = "294x584"
    SMALLER_DOME_SQFT: int = 36100
    TOTAL_INDOOR_SQFT: int = 244200
    TOTAL_PARKING_STALLS: int = 1656
    HOTEL_UNITS: int = 85
    APARTMENT_UNITS: int = 40
    OUTDOOR_SOCCER_FIELDS: int = 2

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
