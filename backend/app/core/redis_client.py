from redis.asyncio import Redis

from app.core.config import get_settings

_redis_client: Redis | None = None


def get_redis() -> Redis:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = Redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


async def verify_redis_connection(client: Redis | None = None) -> bool:
    r = client or get_redis()
    pong = await r.ping()
    if not pong:
        raise RuntimeError("Redis PING failed.")
    return True


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


def tick_channel(symbol: str) -> str:
    return f"invexia:tick:{symbol.strip().upper()}"


def candle_channel(symbol: str, interval: str) -> str:
    return f"invexia:candle:{symbol.strip().upper()}:{interval}"


def portfolio_channel(user_id: int) -> str:
    return f"invexia:portfolio:{user_id}"


def quote_cache_key(symbol: str, exchange: str = "NSE") -> str:
    return f"invexia:quote:{exchange.upper()}:{symbol.strip().upper()}"


def candle_cache_key(symbol: str, interval: str, period: str) -> str:
    return f"invexia:ohlcv:{symbol.strip().upper()}:{interval}:{period}"

