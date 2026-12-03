from functools import lru_cache
from pathlib import Path
from typing import List, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _find_env_file() -> str | None:
    current = Path(__file__).resolve()
    for parent in current.parents:
        candidate = parent / ".env"
        if candidate.is_file():
            return str(candidate)
    return None


def validate_mysql_dsn(value: str, field_name: str = "DATABASE_URL") -> str:
    """Enforce strict MySQL 8 async DSN; reject SQLite, in-memory, or missing URLs."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required and cannot be empty.")
    lowered = cleaned.lower()
    if "sqlite" in lowered or ":memory:" in lowered:
        raise ValueError(
            f"{field_name} cannot use SQLite or in-memory databases; MySQL 8 is strictly required."
        )
    if not (
        lowered.startswith("mysql+asyncmy://")
        or lowered.startswith("mysql+aiomysql://")
    ):
        raise ValueError(
            f"{field_name} must use an async MySQL driver ('mysql+asyncmy://' or 'mysql+aiomysql://')."
        )
    return cleaned


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_find_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_ENV: str = "development"
    APP_NAME: str = "INVEXIA"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = Field(...)
    TEST_DATABASE_URL: str | None = None
    REDIS_URL: str = "redis://127.0.0.1:6379/0"

    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    MARKET_DATA_PROVIDER: str = "yfinance"
    MARKET_POLL_INTERVAL_SECONDS: int = 8
    MARKET_DEFAULT_SYMBOLS: str = "RELIANCE,TCS,INFY,HDFCBANK,ICICIBANK,SBIN"
    YFINANCE_MAX_REQUESTS_PER_MIN: int = 60
    QUOTE_CACHE_TTL_SECONDS: int = 8
    CANDLE_CACHE_TTL_SECONDS: int = 45

    DEFAULT_VIRTUAL_CAPITAL_INR: str = "100000.0000"
    SLIPPAGE_BPS: int = 5
    INTRADAY_SQUARE_OFF_IST: str = "15:15"

    COPILOT_PROVIDER: str = "gemini"
    COPILOT_MODEL: str = "gemini-2.5-flash"
    COPILOT_API_KEY: str = ""

    @field_validator("DATABASE_URL")
    @classmethod
    def _validate_database_url(cls, value: str) -> str:
        return validate_mysql_dsn(value, "DATABASE_URL")

    @field_validator("TEST_DATABASE_URL")
    @classmethod
    def _validate_test_database_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_mysql_dsn(value, "TEST_DATABASE_URL")

    @field_validator("COOKIE_SAMESITE", mode="before")
    @classmethod
    def _normalize_samesite(cls, value: str) -> str:
        cleaned = (value or "lax").strip().lower()
        if cleaned not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be one of: lax, strict, none.")
        return cleaned

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def default_symbols_list(self) -> List[str]:
        return [s.strip().upper() for s in self.MARKET_DEFAULT_SYMBOLS.split(",") if s.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

