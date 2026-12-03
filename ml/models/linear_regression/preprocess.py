"""Causal feature engineering and next-session target preparation."""

import logging
import re
from typing import Optional

import numpy as np
import pandas as pd

from .config import ADDITIONAL_FEATURES, MARKET_FEATURES, TECHNICAL_FEATURES

logger = logging.getLogger(__name__)

_REQUIRED_COLUMNS = ("Open", "High", "Low", "Close", "Volume")
_PRICE_COLUMNS = ("Open", "High", "Low", "Close")


def _normalize_column_name(column: object) -> str:
    normalized = re.sub(r"[\s_-]+", "", str(column)).lower()
    names = {
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "volume": "Volume",
        "adjustedclose": "Adjusted Close",
        "adjclose": "Adjusted Close",
        "date": "Date",
        "datetime": "Date",
    }
    return names.get(normalized, str(column))


def _clean_market_data(data: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(data, pd.DataFrame):
        raise TypeError("Historical market data must be a pandas DataFrame.")
    if data.empty:
        raise ValueError("Historical market data is empty.")

    frame = data.copy()
    frame.columns = [_normalize_column_name(column) for column in frame.columns]
    if len(set(frame.columns)) != len(frame.columns):
        raise ValueError("Input contains duplicate columns after name normalization.")

    if "Date" in frame.columns:
        date_values = pd.to_datetime(frame.pop("Date"), errors="coerce")
        frame.index = date_values
        frame = frame.loc[frame.index.notna()].sort_index()
    elif isinstance(frame.index, pd.DatetimeIndex):
        frame = frame.loc[~frame.index.isna()].sort_index()

    if frame.empty:
        raise ValueError("No rows have a usable date or market-data index.")

    missing_columns = [column for column in _REQUIRED_COLUMNS if column not in frame]
    if missing_columns:
        raise ValueError(
            "Missing required market-data columns: " + ", ".join(missing_columns)
        )

    columns = list(_REQUIRED_COLUMNS)
    if "Adjusted Close" in frame.columns:
        columns.append("Adjusted Close")
    frame = frame.loc[:, columns]
    for column in columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame[column] = frame[column].replace([np.inf, -np.inf], np.nan)

    valid_prices = frame.loc[:, list(_PRICE_COLUMNS)]
    valid_rows = (
        valid_prices.gt(0).all(axis=1)
        & frame["Volume"].ge(0)
        & (frame["High"] >= frame["Low"])
        & (frame["High"] >= frame["Open"])
        & (frame["High"] >= frame["Close"])
        & (frame["Low"] <= frame["Open"])
        & (frame["Low"] <= frame["Close"])
    )
    invalid_row_count = int((~valid_rows).sum())
    frame.loc[~valid_rows, list(_PRICE_COLUMNS) + ["Volume"]] = np.nan

    if isinstance(frame.index, pd.DatetimeIndex):
        frame = frame.loc[~frame.index.duplicated(keep="last")]

    logger.debug(
        "Prepared %d market rows; %d rows have invalid required values.",
        len(frame),
        invalid_row_count,
    )
    return frame


def prepare_features(data: pd.DataFrame) -> pd.DataFrame:
    """Build features using information available on each row's trading date.

    Rows are preserved, including indicator warm-up rows; the training pipeline
    imputes their missing feature values using training data only.
    """
    market = _clean_market_data(data)
    close = market["Close"]
    volume = market["Volume"]
    daily_return = close.pct_change(fill_method=None)

    features = market.loc[:, list(MARKET_FEATURES)].copy()
    if "Adjusted Close" in market.columns:
        features["Adjusted Close"] = market["Adjusted Close"].where(
            market["Adjusted Close"] > 0
        )

    for window in (5, 10, 20, 50):
        features[f"SMA {window}"] = close.rolling(
            window=window, min_periods=window
        ).mean()
    for span in (10, 20, 50):
        features[f"EMA {span}"] = close.ewm(
            span=span, adjust=False, min_periods=span
        ).mean()

    delta = close.diff()
    average_gain = delta.clip(lower=0).rolling(14, min_periods=14).mean()
    average_loss = (-delta.clip(upper=0)).rolling(14, min_periods=14).mean()
    relative_strength = average_gain / average_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + relative_strength))
    rsi = rsi.mask((average_loss == 0) & (average_gain > 0), 100)
    rsi = rsi.mask((average_loss == 0) & (average_gain == 0), 50)
    features["RSI 14"] = rsi

    ema_12 = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema_26 = close.ewm(span=26, adjust=False, min_periods=26).mean()
    macd = ema_12 - ema_26
    macd_signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()
    features["MACD"] = macd
    features["MACD Signal"] = macd_signal
    features["MACD Histogram"] = macd - macd_signal

    rolling_mean = close.rolling(20, min_periods=20).mean()
    rolling_std = close.rolling(20, min_periods=20).std()
    features["Bollinger Upper Band"] = rolling_mean + 2 * rolling_std
    features["Bollinger Lower Band"] = rolling_mean - 2 * rolling_std

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            market["High"] - market["Low"],
            (market["High"] - previous_close).abs(),
            (market["Low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1, skipna=False)
    features["ATR 14"] = true_range.rolling(14, min_periods=14).mean()

    features["Daily Return"] = daily_return
    features["Previous Day Return"] = daily_return.shift(1)
    features["5-Day Return"] = close.pct_change(5, fill_method=None)
    features["10-Day Return"] = close.pct_change(10, fill_method=None)
    features["Volume Change"] = volume.pct_change(fill_method=None)
    features["Rolling Volatility"] = daily_return.rolling(
        20, min_periods=20
    ).std()

    expected_features = MARKET_FEATURES + TECHNICAL_FEATURES + ADDITIONAL_FEATURES
    if "Adjusted Close" in features.columns:
        expected_features.insert(len(MARKET_FEATURES), "Adjusted Close")
    features = features.loc[:, expected_features]
    features = features.replace([np.inf, -np.inf], np.nan)
    return features


def prepare_target(
    data: pd.DataFrame, features: Optional[pd.DataFrame] = None
) -> pd.Series:
    """Return each date's next observed trading-session percentage return."""
    market = _clean_market_data(data)
    next_return = market["Close"].shift(-1).div(market["Close"]).sub(1)
    next_return = next_return.replace([np.inf, -np.inf], np.nan)
    next_return.name = "Next Day Return"
    if features is not None:
        return next_return.reindex(features.index)
    return next_return
