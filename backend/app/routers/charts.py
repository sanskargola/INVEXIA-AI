from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.providers import get_market_data_provider
from app.schemas.market import ChartResponseOut, InstrumentOut
from app.services.market_service import get_ohlcv_candles

router = APIRouter(prefix="/api/v1/charts", tags=["Charts"])


@router.get("/{symbol}/ohlcv", response_model=ChartResponseOut)
async def get_chart_ohlcv(
    symbol: str,
    interval: str = Query(default="1d", pattern="^(1m|5m|15m|1h|1d)$"),
    period: str = Query(default="1y", pattern="^(1d|5d|1mo|3mo|6mo|1y|2y|5y|max)$"),
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    db: AsyncSession = Depends(get_db),
):
    provider = get_market_data_provider()
    inst, candles, market_status = await get_ohlcv_candles(
        db=db,
        provider=provider,
        symbol=symbol,
        interval=interval,
        period=period,
        exchange=exchange,
    )
    return ChartResponseOut(
        instrument=InstrumentOut.model_validate(inst),
        interval=interval,
        period=period,
        market_status=market_status,
        candles=candles,
    )

