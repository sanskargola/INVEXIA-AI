from functools import lru_cache

from app.core.config import get_settings
from app.providers.base import MarketDataProvider
from app.providers.yfinance_provider import YFinanceMarketDataProvider


@lru_cache(maxsize=1)
def get_market_data_provider() -> MarketDataProvider:
    provider_name = get_settings().MARKET_DATA_PROVIDER.strip().lower()
    if provider_name == "yfinance":
        return YFinanceMarketDataProvider()
    raise ValueError(
        f"Unsupported MARKET_DATA_PROVIDER '{provider_name}'. Supported: yfinance."
    )

