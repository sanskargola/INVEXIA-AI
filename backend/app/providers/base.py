from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import List


@dataclass(frozen=True)
class QuoteDTO:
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


@dataclass(frozen=True)
class CandleDTO:
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    adj_close: Decimal
    adj_factor: Decimal
    volume: int
    source: str


@dataclass(frozen=True)
class InstrumentDTO:
    symbol: str
    exchange: str
    provider_symbol: str
    company_name: str
    isin: str | None = None
    sector: str | None = None
    instrument_type: str = "EQUITY"


class MarketDataProvider(ABC):
    """Pluggable external market feed boundary (yfinance default, Broker WS upgradable)."""

    name: str = "base"

    @abstractmethod
    async def connect(self) -> None:
        """Initialize provider resources or upstream session."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Gracefully close provider resources."""

    @abstractmethod
    async def subscribe(self, symbols: List[str]) -> None:
        """Register symbols for live tick tracking."""

    @abstractmethod
    async def get_live_quote(self, symbol: str, exchange: str = "NSE") -> QuoteDTO:
        """Fetch live/last-traded quote for an NSE/BSE symbol or index."""

    @abstractmethod
    async def get_historical_ohlcv(
        self,
        symbol: str,
        interval: str = "1d",
        period: str = "1y",
        start: datetime | None = None,
        end: datetime | None = None,
        exchange: str = "NSE",
    ) -> List[CandleDTO]:
        """Fetch corporate-action-adjusted historical OHLCV candles."""

    @abstractmethod
    async def sync_instruments(self) -> List[InstrumentDTO]:
        """Synchronize live NSE/BSE instrument master list."""

    @abstractmethod
    async def search_remote(self, query: str) -> List[InstrumentDTO]:
        """Search live external exchange symbols matching user query."""

