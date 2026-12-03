from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.providers import get_market_data_provider
from app.schemas.technical import TechnicalResponseOut
from app.services.technical_service import compute_and_persist_technicals

router = APIRouter(prefix="/api/v1/technical", tags=["Technical Analysis"])


@router.get("/{symbol}", response_model=TechnicalResponseOut)
async def get_technical_analysis(
    symbol: str,
    interval: str = Query(default="1d", pattern="^(1m|5m|15m|1h|1d)$"),
    period: str = Query(default="1y", pattern="^(1d|5d|1mo|3mo|6mo|1y|2y|5y)$"),
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    db: AsyncSession = Depends(get_db),
):
    provider = get_market_data_provider()
    return await compute_and_persist_technicals(
        db=db,
        provider=provider,
        symbol=symbol,
        interval=interval,
        period=period,
        exchange=exchange,
    )

