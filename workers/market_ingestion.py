import asyncio
from datetime import datetime, timezone
import json
import logging

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.market_hours import MarketStatus, get_market_session_status
from app.core.redis_client import get_redis, tick_channel
from app.models.market import Instrument, Watchlist
from app.providers import get_market_data_provider
from app.services.market_service import fetch_and_persist_quote, sync_instruments_to_db

logger = logging.getLogger("invexia.worker.ingestion")


async def _collect_tracked_symbols() -> list[tuple[str, str]]:
    settings = get_settings()
    tracked: set[tuple[str, str]] = {
        ("NIFTY50", "INDEX"),
        ("SENSEX", "INDEX"),
        ("BANKNIFTY", "INDEX"),
    }
    for sym in settings.default_symbols_list:
        tracked.add((sym, "NSE"))

    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(Instrument.symbol, Instrument.exchange)
                .join(Watchlist, Watchlist.instrument_id == Instrument.id)
                .distinct()
            )
        ).all()
        for sym, ex in rows:
            tracked.add((sym, ex.value))
    return sorted(tracked)


async def run_ingestion_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    provider = get_market_data_provider()
    redis = get_redis()

    # Initial live instrument sync on worker startup
    try:
        async with AsyncSessionLocal() as db:
            synced = await sync_instruments_to_db(db, provider)
            logger.info("Initial NSE/BSE instrument master sync completed: %d records", synced)
    except Exception as exc:
        logger.warning("Initial instrument sync warning: %s", exc)

    initial_snapshot_done = False

    while not stop_event.is_set():
        session = get_market_session_status()
        should_poll = session.status in {MarketStatus.PRE_OPEN, MarketStatus.LIVE} or not initial_snapshot_done

        if should_poll:
            symbols = await _collect_tracked_symbols()
            for sym, ex in symbols:
                if stop_event.is_set():
                    break
                try:
                    async with AsyncSessionLocal() as db:
                        quote = await fetch_and_persist_quote(db, provider, sym, ex)
                    payload = {
                        "type": "tick" if session.status != MarketStatus.MARKET_CLOSED else "snapshot",
                        "quote": quote.model_dump(mode="json"),
                    }
                    await redis.publish(tick_channel(quote.symbol), json.dumps(payload))
                except Exception as exc:
                    logger.warning("Tick fetch failed for %s (%s): %s", sym, ex, exc)
            initial_snapshot_done = True

        sleep_secs = (
            settings.MARKET_POLL_INTERVAL_SECONDS
            if session.status in {MarketStatus.PRE_OPEN, MarketStatus.LIVE}
            else 60
        )
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=sleep_secs)
        except asyncio.TimeoutError:
            continue

