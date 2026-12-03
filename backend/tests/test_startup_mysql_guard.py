from datetime import datetime, timezone

import pytest

from app.core.config import Settings, validate_mysql_dsn
from app.core.database import build_async_engine, verify_mysql_connection
from app.core.market_hours import MarketStatus, get_market_session_status


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "sqlite:///invexia.db",
        "sqlite+aiosqlite:///:memory:",
        "postgresql+asyncpg://user:pass@localhost/db",
    ],
)
def test_rejects_non_mysql_or_sqlite_dsn(bad_url: str) -> None:
    with pytest.raises(ValueError):
        validate_mysql_dsn(bad_url)


def test_settings_fails_fast_on_sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///tmp.db")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 64)
    with pytest.raises(ValueError, match="SQLite"):
        Settings(_env_file=None)


@pytest.mark.asyncio
async def test_verify_mysql_fails_fast_on_bad_credentials() -> None:
    bad_engine = build_async_engine(
        "mysql+asyncmy://invalid_user:wrong_pass@127.0.0.1:3307/invexia"
    )
    try:
        with pytest.raises(Exception):
            await verify_mysql_connection(bad_engine)
    finally:
        await bad_engine.dispose()


def test_ist_market_hours_state_machine() -> None:
    # Tuesday 2026-12-01 09:05 IST == 03:35 UTC -> PRE_OPEN
    pre_open = get_market_session_status(datetime(2026, 12, 1, 3, 35, tzinfo=timezone.utc))
    assert pre_open.status == MarketStatus.PRE_OPEN

    # Tuesday 2026-12-01 11:00 IST == 05:30 UTC -> LIVE
    live = get_market_session_status(datetime(2026, 12, 1, 5, 30, tzinfo=timezone.utc))
    assert live.status == MarketStatus.LIVE
    assert live.is_auto_square_off_window is False

    # Tuesday 2026-12-01 15:20 IST == 09:50 UTC -> LIVE + auto square-off window
    sq = get_market_session_status(datetime(2026, 12, 1, 9, 50, tzinfo=timezone.utc))
    assert sq.status == MarketStatus.LIVE
    assert sq.is_auto_square_off_window is True

    # Tuesday 2026-12-01 18:15 IST == 12:45 UTC -> MARKET_CLOSED
    after = get_market_session_status(datetime(2026, 12, 1, 12, 45, tzinfo=timezone.utc))
    assert after.status == MarketStatus.MARKET_CLOSED

    # Sunday 2026-12-06 11:00 IST -> MARKET_CLOSED
    weekend = get_market_session_status(datetime(2026, 12, 6, 5, 30, tzinfo=timezone.utc))
    assert weekend.status == MarketStatus.MARKET_CLOSED

    # Republic Day Holiday 2026-01-26 11:00 IST -> MARKET_CLOSED
    holiday = get_market_session_status(datetime(2026, 1, 26, 5, 30, tzinfo=timezone.utc))
    assert holiday.status == MarketStatus.MARKET_CLOSED
