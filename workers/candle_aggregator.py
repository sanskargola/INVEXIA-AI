import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import json
import logging
from typing import Dict

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.redis_client import candle_channel, get_redis
from app.models.market import Timeframe
from app.providers import get_market_data_provider
from app.providers.base import CandleDTO
from app.services.market_service import ensure_instrument, get_ohlcv_candles, upsert_candles

logger = logging.getLogger("invexia.worker.candles")


def _floor_minute(ts: datetime, bucket_minutes: int) -> datetime:
    minute = (ts.minute // bucket_minutes) * bucket_minutes
    return ts.replace(minute=minute, second=0, microsecond=0)


async def _warmup_default_candles() -> None:
    settings = get_settings()
    provider = get_market_data_provider()
    for sym in settings.default_symbols_list:
        try:
            async with AsyncSessionLocal() as db:
                await get_ohlcv_candles(db, provider, sym, interval="1d", period="1y", exchange="NSE")
                await get_ohlcv_candles(db, provider, sym, interval="15m", period="5d", exchange="NSE")
        except Exception as exc:
            logger.warning("Candle warmup failed for %s: %s", sym, exc)


async def run_candle_aggregator_loop(stop_event: asyncio.Event) -> None:
    await _warmup_default_candles()

    redis = get_redis()
    pubsub = redis.pubsub()
    await pubsub.psubscribe("invexia:tick:*")

    active_bars: Dict[tuple[str, str], dict] = {}
    provider = get_market_data_provider()

    try:
        while not stop_event.is_set():
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if not msg or msg.get("type") != "pmessage":
                await asyncio.sleep(0.1)
                continue
            raw = msg.get("data")
            if not raw:
                continue
            try:
                event = json.loads(raw)
            except json.JSONDecodeError:
                continue

            if event.get("type") != "tick":
                continue
            quote = event.get("quote") or {}
            symbol = str(quote.get("symbol", "")).upper()
            exchange = str(quote.get("exchange", "NSE"))
            if not symbol or exchange == "INDEX":
                continue

            ltp = Decimal(str(quote["ltp"]))
            ts = datetime.fromisoformat(quote["timestamp"]).replace(tzinfo=None)

            for tf_str, bucket_mins in (("1m", 1), ("5m", 5)):
                bucket_ts = _floor_minute(ts, bucket_mins)
                key = (symbol, tf_str)
                bar = active_bars.get(key)
                if bar is None or bar["timestamp"] != bucket_ts:
                    if bar is not None:
                        try:
                            async with AsyncSessionLocal() as db:
                                inst = await ensure_instrument(db, provider, symbol, exchange)
                                await upsert_candles(
                                    db,
                                    inst.id,
                                    Timeframe(tf_str),
                                    [
                                        CandleDTO(
                                            timestamp=bar["timestamp"],
                                            open=bar["open"],
                                            high=bar["high"],
                                            low=bar["low"],
                                            close=bar["close"],
                                            adj_close=bar["close"],
                                            adj_factor=Decimal("1.000000"),
                                            volume=bar["volume"],
                                            source="aggregator",
                                        )
                                    ],
                                )
                        except Exception as exc:
                            logger.warning("Candle upsert error %s %s: %s", symbol, tf_str, exc)

                    bar = {
                        "timestamp": bucket_ts,
                        "open": ltp,
                        "high": ltp,
                        "low": ltp,
                        "close": ltp,
                        "volume": int(quote.get("volume", 0) or 0),
                    }
                    active_bars[key] = bar
                else:
                    bar["high"] = max(bar["high"], ltp)
                    bar["low"] = min(bar["low"], ltp)
                    bar["close"] = ltp

                await redis.publish(
                    candle_channel(symbol, tf_str),
                    json.dumps(
                        {
                            "type": "candle",
                            "symbol": symbol,
                            "interval": tf_str,
                            "candle": {
                                "timestamp": bar["timestamp"].isoformat(),
                                "open": str(bar["open"]),
                                "high": str(bar["high"]),
                                "low": str(bar["low"]),
                                "close": str(bar["close"]),
                                "volume": bar["volume"],
                            },
                        }
                    ),
                )
    except asyncio.CancelledError:
        pass
    finally:
        await pubsub.aclose()

