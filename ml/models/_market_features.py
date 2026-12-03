"""Causal OHLCV validation and indicators shared by independent model packages."""

import re
from typing import Optional

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ("Open", "High", "Low", "Close", "Volume")


def clean_market_data(data: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(data, pd.DataFrame):
        raise TypeError("Historical market data must be a pandas DataFrame.")
    if data.empty:
        raise ValueError("Historical market data is empty.")
    frame = data.copy()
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
    frame.columns = [
        names.get(re.sub(r"[\s_-]+", "", str(c)).lower(), str(c))
        for c in frame.columns
    ]
    if len(set(frame.columns)) != len(frame.columns):
        raise ValueError("Input contains duplicate normalized column names.")
    if "Date" in frame.columns:
        frame.index = pd.to_datetime(frame.pop("Date"), errors="coerce")
        frame = frame.loc[frame.index.notna()].sort_index()
    elif isinstance(frame.index, pd.DatetimeIndex):
        frame = frame.loc[frame.index.notna()].sort_index()
    if frame.empty:
        raise ValueError("No rows have a usable date or market-data index.")
    missing = [c for c in REQUIRED_COLUMNS if c not in frame]
    if missing:
        raise ValueError("Missing required market-data columns: " + ", ".join(missing))
    columns = list(REQUIRED_COLUMNS)
    if "Adjusted Close" in frame:
        columns.append("Adjusted Close")
    frame = frame.loc[:, columns]
    for column in columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").replace(
            [np.inf, -np.inf], np.nan
        )
    prices = frame[["Open", "High", "Low", "Close"]]
    valid = (
        prices.gt(0).all(axis=1)
        & frame["Volume"].ge(0)
        & frame["High"].ge(frame["Low"])
        & frame["High"].ge(frame["Open"])
        & frame["High"].ge(frame["Close"])
        & frame["Low"].le(frame["Open"])
        & frame["Low"].le(frame["Close"])
    )
    frame.loc[~valid, list(REQUIRED_COLUMNS)] = np.nan
    if "Adjusted Close" in frame:
        frame["Adjusted Close"] = frame["Adjusted Close"].where(
            frame["Adjusted Close"] > 0
        )
    if isinstance(frame.index, pd.DatetimeIndex):
        frame = frame.loc[~frame.index.duplicated(keep="last")]
    return frame


def prepare_market_features(data: pd.DataFrame) -> pd.DataFrame:
    """Return causal feature superset. Rolling values include current row only."""
    market = clean_market_data(data)
    close, volume = market["Close"], market["Volume"]
    daily_return = close.pct_change(fill_method=None)
    features = market.copy()
    features["Daily Return"] = daily_return
    features["Previous Day Return"] = daily_return.shift(1)
    features["Price Change Percentage"] = daily_return
    for window in (5, 10, 20, 50):
        features[f"SMA {window}"] = close.rolling(window, min_periods=window).mean()
    for span in (10, 20, 50):
        features[f"EMA {span}"] = close.ewm(
            span=span, adjust=False, min_periods=span
        ).mean()
    for window in (5, 10, 20):
        features[f"{window}-Day Return"] = close.pct_change(window, fill_method=None)
        features[f"{window}-Day Volatility"] = daily_return.rolling(
            window, min_periods=window
        ).std()
    features["Price Momentum"] = close.pct_change(10, fill_method=None)
    features["High-Low Range"] = (
        (market["High"] - market["Low"]) / close
    )
    delta = close.diff()
    gains = delta.clip(lower=0).rolling(14, min_periods=14).mean()
    losses = (-delta.clip(upper=0)).rolling(14, min_periods=14).mean()
    rs = gains / losses.replace(0, np.nan)
    rsi = 100 - 100 / (1 + rs)
    rsi = rsi.mask((losses == 0) & (gains > 0), 100)
    rsi = rsi.mask((losses == 0) & (gains == 0), 50)
    features["RSI 14"] = rsi
    ema12 = close.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26 = close.ewm(span=26, adjust=False, min_periods=26).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()
    features["MACD"] = macd
    features["MACD Signal"] = signal
    features["MACD Histogram"] = macd - signal
    mean20 = close.rolling(20, min_periods=20).mean()
    std20 = close.rolling(20, min_periods=20).std()
    features["Bollinger Upper Band"] = mean20 + 2 * std20
    features["Bollinger Lower Band"] = mean20 - 2 * std20
    previous_close = close.shift(1)
    tr = pd.concat(
        [
            market["High"] - market["Low"],
            (market["High"] - previous_close).abs(),
            (market["Low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1, skipna=False)
    features["ATR 14"] = tr.rolling(14, min_periods=14).mean()
    features["Volume Change"] = volume.pct_change(fill_method=None)
    features["Average Volume"] = volume.rolling(20, min_periods=20).mean()
    features["Relative Volume"] = volume / features["Average Volume"].replace(0, np.nan)
    typical = (market["High"] + market["Low"] + close) / 3
    volume_sum = volume.rolling(20, min_periods=20).sum()
    features["VWAP"] = (
        (typical * volume).rolling(20, min_periods=20).sum()
        / volume_sum.where(volume_sum > 0)
    )
    features["Rolling Volatility"] = features["20-Day Volatility"]
    return features.replace([np.inf, -np.inf], np.nan)


def prepare_next_return(
    data: pd.DataFrame, features: Optional[pd.DataFrame] = None
) -> pd.Series:
    market = clean_market_data(data)
    target = market["Close"].shift(-1).div(market["Close"]).sub(1)
    target = target.replace([np.inf, -np.inf], np.nan)
    target.name = "Next Day Return"
    return target.reindex(features.index) if features is not None else target
