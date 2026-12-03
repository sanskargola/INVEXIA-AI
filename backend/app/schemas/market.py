from datetime import datetime
from decimal import Decimal
from typing import List

from pydantic import BaseModel, ConfigDict


class MarketStatusOut(BaseModel):
    status: str
    ist_time: datetime
    is_trading_day: bool
    is_auto_square_off_window: bool
    reason: str
    next_open_ist: datetime


class InstrumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    exchange: str
    provider_symbol: str
    company_name: str
    isin: str | None = None
    sector: str | None = None
    instrument_type: str
    last_price: Decimal | None = None
    prev_close: Decimal | None = None
    last_volume: int | None = None
    last_tick_at: datetime | None = None


class QuoteOut(BaseModel):
    symbol: str
    exchange: str
    provider_symbol: str
    company_name: str
    ltp: Decimal
    prev_close: Decimal
    change: Decimal
    pct_change: Decimal
    open: Decimal
    high: Decimal
    low: Decimal
    volume: int
    timestamp: datetime
    source: str
    market_status: MarketStatusOut


class CandleOut(BaseModel):
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    adj_close: Decimal
    adj_factor: Decimal
    volume: int


class ChartResponseOut(BaseModel):
    instrument: InstrumentOut
    interval: str
    period: str
    market_status: MarketStatusOut
    candles: List[CandleOut]


class IndicesResponseOut(BaseModel):
    market_status: MarketStatusOut
    indices: List[QuoteOut]


class TrendingResponseOut(BaseModel):
    market_status: MarketStatusOut
    stocks: List[QuoteOut]


class SyncInstrumentsResponseOut(BaseModel):
    synced_count: int
    source: str

