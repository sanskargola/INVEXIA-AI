from datetime import datetime
from decimal import Decimal
from typing import List

from pydantic import BaseModel


class TechnicalSeriesPointOut(BaseModel):
    timestamp: datetime
    close: Decimal
    rsi_14: Decimal | None = None
    macd: Decimal | None = None
    macd_signal: Decimal | None = None
    macd_hist: Decimal | None = None
    sma_20: Decimal | None = None
    sma_50: Decimal | None = None
    ema_12: Decimal | None = None
    ema_26: Decimal | None = None
    bb_upper: Decimal | None = None
    bb_middle: Decimal | None = None
    bb_lower: Decimal | None = None
    atr_14: Decimal | None = None
    vwap: Decimal | None = None
    stoch_rsi_k: Decimal | None = None
    stoch_rsi_d: Decimal | None = None


class TechnicalSnapshotOut(BaseModel):
    symbol: str
    exchange: str
    timeframe: str
    computed_at: datetime
    latest_close: Decimal
    rsi_14: Decimal | None = None
    macd: Decimal | None = None
    macd_signal: Decimal | None = None
    macd_hist: Decimal | None = None
    sma_20: Decimal | None = None
    sma_50: Decimal | None = None
    ema_12: Decimal | None = None
    ema_26: Decimal | None = None
    bb_upper: Decimal | None = None
    bb_middle: Decimal | None = None
    bb_lower: Decimal | None = None
    atr_14: Decimal | None = None
    vwap: Decimal | None = None
    stoch_rsi_k: Decimal | None = None
    stoch_rsi_d: Decimal | None = None
    summary_signal: str
    insufficient_history: bool = False


class TechnicalResponseOut(BaseModel):
    snapshot: TechnicalSnapshotOut
    series: List[TechnicalSeriesPointOut]

