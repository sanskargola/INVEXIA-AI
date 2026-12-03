import asyncio
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.market_hours import get_market_session_status
from app.providers import get_market_data_provider
from app.schemas.market import (
    IndicesResponseOut,
    InstrumentOut,
    QuoteOut,
    SyncInstrumentsResponseOut,
    TrendingResponseOut,
)
from app.services.live_feed_service import (
    YAHOO_BUNDLES,
    fetch_live_chart_series,
    fetch_live_ipos,
    fetch_live_market_news,
    fetch_live_mutual_funds,
    fetch_mf_nav_history,
    fetch_yahoo_bundle,
    search_live_mutual_funds,
)
from app.services.market_service import (
    fetch_and_persist_quote,
    get_indices_snapshot,
    get_trending_stocks,
    search_instruments,
    sync_instruments_to_db,
    to_market_status_out,
)

router = APIRouter(prefix="/api/v1/stocks", tags=["Stocks"])


@router.get("/batch-quotes")
async def batch_quotes(
    symbols: str = Query(..., min_length=1, max_length=500),
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    db: AsyncSession = Depends(get_db),
):
    provider = get_market_data_provider()
    symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()][:25]
    # Pre-warm Redis quote cache concurrently across symbols
    await asyncio.gather(
        *(provider.get_live_quote(sym, exchange) for sym in symbol_list),
        return_exceptions=True,
    )
    quotes: List[QuoteOut] = []
    for sym in symbol_list:
        try:
            q = await fetch_and_persist_quote(db, provider, sym, exchange)
            quotes.append(q)
        except Exception:
            continue
    return {
        "market_status": to_market_status_out(get_market_session_status()),
        "quotes": quotes,
    }


@router.get("/live-feed/{category}")
async def get_live_category_feed(
    category: str,
    subfilter: str | None = Query(default=None, max_length=64),
):
    cat = category.strip().lower()
    if cat in YAHOO_BUNDLES:
        return await fetch_yahoo_bundle(cat, subfilter=subfilter)
    if cat == "ipo":
        return await fetch_live_ipos(subfilter=subfilter)
    if cat == "mutual_funds":
        return await fetch_live_mutual_funds(subfilter=subfilter)
    if cat == "news":
        return await fetch_live_market_news()
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Unsupported live feed category '{category}'.",
    )


@router.get("/search-mf")
async def search_mutual_funds_endpoint(
    q: str = Query(..., min_length=2, max_length=64),
    limit: int = Query(default=5, ge=1, le=10),
):
    return await search_live_mutual_funds(q=q, limit=limit)


@router.get("/live-chart")
async def get_live_chart(
    symbol: str = Query(..., min_length=1, max_length=32),
    interval: str = Query(default="1d", pattern="^(15m|1h|1d)$"),
    period: str = Query(default="6mo", pattern="^(5d|1mo|3mo|6mo|1y)$"),
):
    return await fetch_live_chart_series(symbol=symbol, interval=interval, period=period)


@router.get("/mf-history/{scheme_code}")
async def get_mf_history(scheme_code: str):
    return await fetch_mf_nav_history(scheme_code)


@router.get("/search", response_model=List[InstrumentOut])
async def search_stocks(
    q: str = Query(default="", max_length=64),
    exchange: str | None = Query(default=None, pattern="^(NSE|BSE|INDEX)$"),
    limit: int = Query(default=20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    provider = get_market_data_provider()
    rows = await search_instruments(db, provider, q, exchange, limit)
    return [InstrumentOut.model_validate(r) for r in rows]


@router.get("/indices", response_model=IndicesResponseOut)
async def indices_snapshot(db: AsyncSession = Depends(get_db)):
    provider = get_market_data_provider()
    market_status, indices = await get_indices_snapshot(db, provider)
    return IndicesResponseOut(market_status=market_status, indices=indices)


@router.get("/trending", response_model=TrendingResponseOut)
async def trending_stocks(db: AsyncSession = Depends(get_db)):
    provider = get_market_data_provider()
    market_status, stocks = await get_trending_stocks(db, provider)
    return TrendingResponseOut(market_status=market_status, stocks=stocks)


@router.get("/{symbol}/quote", response_model=QuoteOut)
async def stock_quote(
    symbol: str,
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    db: AsyncSession = Depends(get_db),
):
    provider = get_market_data_provider()
    return await fetch_and_persist_quote(db, provider, symbol, exchange)


@router.post("/sync", response_model=SyncInstrumentsResponseOut)
async def sync_instruments(db: AsyncSession = Depends(get_db)):
    provider = get_market_data_provider()
    count = await sync_instruments_to_db(db, provider)
    return SyncInstrumentsResponseOut(synced_count=count, source=provider.name)

