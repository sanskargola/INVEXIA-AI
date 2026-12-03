from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.analytics_service import fetch_live_fundamentals, fetch_live_sentiment

router = APIRouter(prefix="/api/v1/analytics", tags=["Fundamentals & Sentiment"])


@router.get("/{symbol}/fundamentals")
async def get_fundamentals(
    symbol: str,
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
):
    return await fetch_live_fundamentals(symbol, exchange)


@router.get("/{symbol}/sentiment")
async def get_sentiment(
    symbol: str,
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    db: AsyncSession = Depends(get_db),
):
    return await fetch_live_sentiment(db, symbol, exchange)
