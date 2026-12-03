from abc import abstractmethod
from typing import AsyncIterator

from app.providers.base import MarketDataProvider, QuoteDTO


class BrokerWebSocketProvider(MarketDataProvider):
    """
    Upgrade extension point for sub-second Indian Broker WebSocket feeds
    (Angel One SmartAPI, Upstox v2, DhanHQ, or Zerodha Kite Connect).
    Business services and workers consume ticks identically via MarketDataProvider.
    """

    @abstractmethod
    async def authenticate_session(self) -> None:
        """Authenticate broker API credentials / TOTP / access token."""

    @abstractmethod
    async def stream_ticks(self) -> AsyncIterator[QuoteDTO]:
        """Yield real-time QuoteDTO updates as binary/JSON broker ticks arrive."""
        if False:
            yield  # pragma: no cover

