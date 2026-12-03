import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import logging
from typing import List

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.market_hours import MarketSessionInfo, get_market_session_status
from app.models.market import ExchangeType, Instrument, InstrumentType, OhlcvCandle, Timeframe
from app.providers.base import CandleDTO, InstrumentDTO, MarketDataProvider
from app.providers.yfinance_provider import resolve_provider_symbol
from app.schemas.market import (
    CandleOut,
    InstrumentOut,
    MarketStatusOut,
    QuoteOut,
)

logger = logging.getLogger(__name__)

PERIOD_TO_DAYS = {
    "1d": 2,
    "5d": 7,
    "1mo": 32,
    "3mo": 95,
    "6mo": 185,
    "1y": 370,
    "2y": 740,
    "5y": 1830,
    "max": 36500,
}


def to_market_status_out(info: MarketSessionInfo) -> MarketStatusOut:
    return MarketStatusOut(
        status=info.status.value,
        ist_time=info.ist_time,
        is_trading_day=info.is_trading_day,
        is_auto_square_off_window=info.is_auto_square_off_window,
        reason=info.reason,
        next_open_ist=info.next_open_ist,
    )


async def upsert_instruments(db: AsyncSession, items: List[InstrumentDTO]) -> int:
    if not items:
        return 0
    rows = [
        {
            "symbol": item.symbol,
            "exchange": ExchangeType(item.exchange),
            "provider_symbol": item.provider_symbol,
            "company_name": item.company_name,
            "isin": item.isin,
            "sector": item.sector,
            "instrument_type": InstrumentType(item.instrument_type),
        }
        for item in items
    ]
    total = 0
    for i in range(0, len(rows), 500):
        chunk = rows[i : i + 500]
        stmt = mysql_insert(Instrument).values(chunk)
        stmt = stmt.on_duplicate_key_update(
            company_name=stmt.inserted.company_name,
            isin=stmt.inserted.isin,
            sector=stmt.inserted.sector,
        )
        await db.execute(stmt)
        total += len(chunk)
    await db.commit()
    return total


async def sync_instruments_to_db(db: AsyncSession, provider: MarketDataProvider) -> int:
    items = await provider.sync_instruments()
    return await upsert_instruments(db, items)


async def ensure_instrument(
    db: AsyncSession,
    provider: MarketDataProvider,
    symbol: str,
    exchange: str = "NSE",
) -> Instrument:
    norm_sym, norm_ex, prov_sym = resolve_provider_symbol(symbol, exchange)
    inst = await db.scalar(
        select(Instrument).where(
            or_(
                Instrument.provider_symbol == prov_sym,
                (Instrument.symbol == norm_sym) & (Instrument.exchange == ExchangeType(norm_ex)),
            )
        )
    )
    if inst is not None:
        return inst

    try:
        quote = await provider.get_live_quote(norm_sym, norm_ex)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Instrument '{symbol}' could not be resolved from live NSE/BSE feeds ({exc}).",
        )

    stmt = mysql_insert(Instrument).values(
        symbol=quote.symbol,
        exchange=ExchangeType(quote.exchange),
        provider_symbol=quote.provider_symbol,
        company_name=quote.company_name,
        instrument_type=InstrumentType.INDEX if quote.exchange == "INDEX" else InstrumentType.EQUITY,
        last_price=quote.ltp,
        prev_close=quote.prev_close,
        last_volume=quote.volume,
        last_tick_at=quote.timestamp,
    )
    stmt = stmt.on_duplicate_key_update(
        last_price=stmt.inserted.last_price,
        prev_close=stmt.inserted.prev_close,
        last_volume=stmt.inserted.last_volume,
        last_tick_at=stmt.inserted.last_tick_at,
    )
    await db.execute(stmt)
    await db.commit()

    inst = await db.scalar(
        select(Instrument).where(Instrument.provider_symbol == quote.provider_symbol)
    )
    assert inst is not None
    return inst


async def search_instruments(
    db: AsyncSession,
    provider: MarketDataProvider,
    query: str,
    exchange: str | None = None,
    limit: int = 20,
) -> List[Instrument]:
    q_clean = query.strip()
    stmt = select(Instrument).where(Instrument.is_active.is_(True))
    if exchange:
        stmt = stmt.where(Instrument.exchange == ExchangeType(exchange.upper()))
    if q_clean:
        pattern = f"%{q_clean}%"
        stmt = stmt.where(
            or_(
                Instrument.symbol.ilike(pattern),
                Instrument.company_name.ilike(pattern),
            )
        )
    stmt = stmt.order_by(Instrument.symbol.asc()).limit(limit)
    rows = list((await db.scalars(stmt)).all())

    if q_clean and len(rows) < 5:
        remote = await provider.search_remote(q_clean)
        if exchange:
            remote = [r for r in remote if r.exchange == exchange.upper()]
        if remote:
            await upsert_instruments(db, remote)
            rows = list((await db.scalars(stmt)).all())
    return rows


async def fetch_and_persist_quote(
    db: AsyncSession,
    provider: MarketDataProvider,
    symbol: str,
    exchange: str = "NSE",
) -> QuoteOut:
    inst = await ensure_instrument(db, provider, symbol, exchange)
    market_info = get_market_session_status()
    market_out = to_market_status_out(market_info)

    try:
        q = await provider.get_live_quote(inst.symbol, inst.exchange.value)
        inst.last_price = q.ltp
        inst.prev_close = q.prev_close
        inst.last_volume = q.volume
        inst.last_tick_at = q.timestamp
        await db.commit()
        return QuoteOut(
            symbol=inst.symbol,
            exchange=inst.exchange.value,
            provider_symbol=inst.provider_symbol,
            company_name=inst.company_name,
            ltp=q.ltp,
            prev_close=q.prev_close,
            change=q.change,
            pct_change=q.pct_change,
            open=q.open,
            high=q.high,
            low=q.low,
            volume=q.volume,
            timestamp=q.timestamp,
            source=q.source,
            market_status=market_out,
        )
    except Exception as exc:
        if inst.last_price is not None:
            prev = inst.prev_close or inst.last_price
            chg = inst.last_price - prev
            pct = ((chg / prev) * Decimal("100")).quantize(Decimal("0.0001")) if prev > 0 else Decimal("0.0000")
            return QuoteOut(
                symbol=inst.symbol,
                exchange=inst.exchange.value,
                provider_symbol=inst.provider_symbol,
                company_name=inst.company_name,
                ltp=inst.last_price,
                prev_close=prev,
                change=chg,
                pct_change=pct,
                open=inst.last_price,
                high=inst.last_price,
                low=inst.last_price,
                volume=inst.last_volume or 0,
                timestamp=inst.last_tick_at or datetime.now(timezone.utc).replace(tzinfo=None),
                source="mysql_last_persisted",
                market_status=market_out,
            )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Live quote temporarily unavailable for {symbol}: {exc}",
        )


async def upsert_candles(
    db: AsyncSession,
    instrument_id: int,
    timeframe: Timeframe,
    candles: List[CandleDTO],
) -> int:
    if not candles:
        return 0
    rows = [
        {
            "instrument_id": instrument_id,
            "timeframe": timeframe,
            "timestamp": c.timestamp,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "adj_close": c.adj_close,
            "adj_factor": c.adj_factor,
            "volume": c.volume,
            "source_provider": c.source,
        }
        for c in candles
    ]
    total = 0
    for i in range(0, len(rows), 500):
        chunk = rows[i : i + 500]
        stmt = mysql_insert(OhlcvCandle).values(chunk)
        stmt = stmt.on_duplicate_key_update(
            open=stmt.inserted.open,
            high=stmt.inserted.high,
            low=stmt.inserted.low,
            close=stmt.inserted.close,
            adj_close=stmt.inserted.adj_close,
            adj_factor=stmt.inserted.adj_factor,
            volume=stmt.inserted.volume,
            source_provider=stmt.inserted.source_provider,
        )
        await db.execute(stmt)
        total += len(chunk)
    await db.commit()
    return total


async def get_ohlcv_candles(
    db: AsyncSession,
    provider: MarketDataProvider,
    symbol: str,
    interval: str = "1d",
    period: str = "1y",
    exchange: str = "NSE",
) -> tuple[Instrument, List[CandleOut], MarketStatusOut]:
    try:
        tf = Timeframe(interval)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported interval. Allowed: 1m, 5m, 15m, 1h, 1d.",
        )

    inst = await ensure_instrument(db, provider, symbol, exchange)

    try:
        live_candles = await provider.get_historical_ohlcv(
            symbol=inst.symbol,
            interval=tf.value,
            period=period,
            exchange=inst.exchange.value,
        )
        if live_candles:
            await upsert_candles(db, inst.id, tf, live_candles)
    except Exception as exc:
        logger.warning("Upstream OHLCV fetch error for %s (%s): %s", inst.symbol, tf.value, exc)

    days = PERIOD_TO_DAYS.get(period, 370)
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    rows = list(
        (
            await db.scalars(
                select(OhlcvCandle)
                .where(
                    OhlcvCandle.instrument_id == inst.id,
                    OhlcvCandle.timeframe == tf,
                    OhlcvCandle.timestamp >= cutoff,
                )
                .order_by(OhlcvCandle.timestamp.asc())
            )
        ).all()
    )
    if not rows:
        # Fallback to any real persisted bars for this timeframe if cutoff yielded empty
        rows = list(
            (
                await db.scalars(
                    select(OhlcvCandle)
                    .where(
                        OhlcvCandle.instrument_id == inst.id,
                        OhlcvCandle.timeframe == tf,
                    )
                    .order_by(OhlcvCandle.timestamp.asc())
                )
            ).all()
        )

    market_out = to_market_status_out(get_market_session_status())
    candles_out = [
        CandleOut(
            timestamp=r.timestamp,
            open=r.open,
            high=r.high,
            low=r.low,
            close=r.close,
            adj_close=r.adj_close,
            adj_factor=r.adj_factor,
            volume=r.volume,
        )
        for r in rows
    ]
    return inst, candles_out, market_out


async def get_indices_snapshot(
    db: AsyncSession, provider: MarketDataProvider
) -> tuple[MarketStatusOut, List[QuoteOut]]:
    market_out = to_market_status_out(get_market_session_status())
    targets = [("NIFTY50", "INDEX"), ("SENSEX", "INDEX"), ("BANKNIFTY", "INDEX")]
    results: List[QuoteOut] = []
    for sym, ex in targets:
        try:
            q = await fetch_and_persist_quote(db, provider, sym, ex)
            results.append(q)
        except Exception as exc:
            logger.warning("Index quote failed for %s: %s", sym, exc)
    return market_out, results


async def get_trending_stocks(
    db: AsyncSession, provider: MarketDataProvider
) -> tuple[MarketStatusOut, List[QuoteOut]]:
    market_out = to_market_status_out(get_market_session_status())
    symbols = get_settings().default_symbols_list
    results: List[QuoteOut] = []
    for sym in symbols:
        try:
            q = await fetch_and_persist_quote(db, provider, sym, "NSE")
            results.append(q)
        except Exception as exc:
            logger.warning("Trending quote failed for %s: %s", sym, exc)
    results.sort(key=lambda item: abs(item.pct_change), reverse=True)
    return market_out, results

