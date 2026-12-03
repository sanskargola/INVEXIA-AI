from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


class MarketStatus(str, Enum):
    PRE_OPEN = "PRE_OPEN"
    LIVE = "LIVE"
    MARKET_CLOSED = "MARKET_CLOSED"


# Official NSE Equity Trading Holidays (2025-2026)
NSE_HOLIDAYS: set[date] = {
    # 2025
    date(2025, 2, 26),
    date(2025, 3, 14),
    date(2025, 3, 31),
    date(2025, 4, 10),
    date(2025, 4, 14),
    date(2025, 4, 18),
    date(2025, 5, 1),
    date(2025, 8, 15),
    date(2025, 8, 27),
    date(2025, 10, 2),
    date(2025, 10, 21),
    date(2025, 10, 22),
    date(2025, 11, 5),
    date(2025, 12, 25),
    # 2026
    date(2026, 1, 26),
    date(2026, 3, 3),
    date(2026, 3, 26),
    date(2026, 3, 31),
    date(2026, 4, 3),
    date(2026, 4, 14),
    date(2026, 5, 1),
    date(2026, 5, 28),
    date(2026, 6, 26),
    date(2026, 9, 14),
    date(2026, 10, 2),
    date(2026, 10, 20),
    date(2026, 11, 10),
    date(2026, 11, 24),
    date(2026, 12, 25),
}

PRE_OPEN_START = time(9, 0)
MARKET_LIVE_START = time(9, 15)
INTRADAY_SQUARE_OFF_TIME = time(15, 15)
MARKET_CLOSE_TIME = time(15, 30)


@dataclass(frozen=True)
class MarketSessionInfo:
    status: MarketStatus
    ist_time: datetime
    is_trading_day: bool
    is_auto_square_off_window: bool
    reason: str
    next_open_ist: datetime


def is_nse_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in NSE_HOLIDAYS


def _next_trading_open(current_ist: datetime) -> datetime:
    candidate_date = current_ist.date()
    if current_ist.time() >= PRE_OPEN_START or not is_nse_trading_day(candidate_date):
        candidate_date += timedelta(days=1)
    while not is_nse_trading_day(candidate_date):
        candidate_date += timedelta(days=1)
    return datetime.combine(candidate_date, MARKET_LIVE_START, tzinfo=IST)


def get_market_session_status(now_utc: datetime | None = None) -> MarketSessionInfo:
    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    ist_now = ref_utc.astimezone(IST)
    today = ist_now.date()
    t = ist_now.time()
    trading_day = is_nse_trading_day(today)

    if not trading_day:
        reason = "NSE holiday" if today in NSE_HOLIDAYS else "Weekend"
        return MarketSessionInfo(
            status=MarketStatus.MARKET_CLOSED,
            ist_time=ist_now,
            is_trading_day=False,
            is_auto_square_off_window=False,
            reason=f"Market closed ({reason})",
            next_open_ist=_next_trading_open(ist_now),
        )

    if PRE_OPEN_START <= t < MARKET_LIVE_START:
        return MarketSessionInfo(
            status=MarketStatus.PRE_OPEN,
            ist_time=ist_now,
            is_trading_day=True,
            is_auto_square_off_window=False,
            reason="NSE pre-open call auction (09:00-09:15 IST)",
            next_open_ist=datetime.combine(today, MARKET_LIVE_START, tzinfo=IST),
        )

    if MARKET_LIVE_START <= t < MARKET_CLOSE_TIME:
        return MarketSessionInfo(
            status=MarketStatus.LIVE,
            ist_time=ist_now,
            is_trading_day=True,
            is_auto_square_off_window=(t >= INTRADAY_SQUARE_OFF_TIME),
            reason="NSE/BSE regular session live (09:15-15:30 IST)",
            next_open_ist=_next_trading_open(ist_now),
        )

    reason = (
        "Before market open (opens 09:00 IST)"
        if t < PRE_OPEN_START
        else "After market close (15:30 IST)"
    )
    return MarketSessionInfo(
        status=MarketStatus.MARKET_CLOSED,
        ist_time=ist_now,
        is_trading_day=True,
        is_auto_square_off_window=False,
        reason=reason,
        next_open_ist=_next_trading_open(ist_now),
    )

