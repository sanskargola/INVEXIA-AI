from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List

import numpy as np
import pandas as pd
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.market_hours import IST
from app.models.market import SummarySignal, TechnicalSignal, Timeframe
from app.providers.base import MarketDataProvider
from app.schemas.technical import (
    TechnicalResponseOut,
    TechnicalSeriesPointOut,
    TechnicalSnapshotOut,
)
from app.services.market_service import get_ohlcv_candles


def _dec(val: float | int | None, places: str = "0.0001") -> Decimal | None:
    if val is None or pd.isna(val) or np.isinf(val):
        return None
    return Decimal(str(float(val))).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def compute_indicators_dataframe(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """
    Compute causal, vectorized technical indicators strictly from bars <= t
    on corporate-action-adjusted OHLCV columns: timestamp, open, high, low, close, volume.
    """
    out = df.copy()
    close = out["close"].astype(float)
    high = out["high"].astype(float)
    low = out["low"].astype(float)
    volume = out["volume"].astype(float)

    # Moving averages
    out["sma_20"] = close.rolling(window=20, min_periods=20).mean()
    out["sma_50"] = close.rolling(window=50, min_periods=50).mean()
    out["ema_12"] = close.ewm(span=12, adjust=False, min_periods=12).mean()
    out["ema_26"] = close.ewm(span=26, adjust=False, min_periods=26).mean()

    # MACD (12, 26, 9)
    out["macd"] = out["ema_12"] - out["ema_26"]
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False, min_periods=9).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    # RSI (14) via Wilder's smoothing
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / 14.0, adjust=False, min_periods=14).mean()
    avg_loss = loss.ewm(alpha=1.0 / 14.0, adjust=False, min_periods=14).mean()
    rs = np.where(avg_loss == 0.0, np.where(avg_gain > 0.0, np.inf, 1.0), avg_gain / avg_loss)
    out["rsi_14"] = np.where(
        avg_gain.isna() | avg_loss.isna(),
        np.nan,
        np.where(avg_loss == 0.0, np.where(avg_gain > 0.0, 100.0, 50.0), 100.0 - (100.0 / (1.0 + rs))),
    )

    # Bollinger Bands (20, 2)
    bb_std = close.rolling(window=20, min_periods=20).std(ddof=0)
    out["bb_middle"] = out["sma_20"]
    out["bb_upper"] = out["bb_middle"] + (2.0 * bb_std)
    out["bb_lower"] = out["bb_middle"] - (2.0 * bb_std)

    # ATR (14)
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr_14"] = tr.ewm(alpha=1.0 / 14.0, adjust=False, min_periods=14).mean()

    # VWAP (session-reset per IST trading day for intraday; 20-bar rolling VWAP for daily)
    typical_price = (high + low + close) / 3.0
    tp_vol = typical_price * volume
    if timeframe in {"1m", "5m", "15m", "1h"}:
        ts_utc = pd.to_datetime(out["timestamp"], utc=True)
        ist_dates = ts_utc.dt.tz_convert(IST).dt.date
        cum_tp_vol = tp_vol.groupby(ist_dates).cumsum()
        cum_vol = volume.groupby(ist_dates).cumsum()
        out["vwap"] = np.where(cum_vol > 0, cum_tp_vol / cum_vol, np.nan)
    else:
        roll_tp_vol = tp_vol.rolling(window=20, min_periods=1).sum()
        roll_vol = volume.rolling(window=20, min_periods=1).sum()
        out["vwap"] = np.where(roll_vol > 0, roll_tp_vol / roll_vol, np.nan)

    # Stochastic RSI (14, 3, 3)
    rsi_series = pd.Series(out["rsi_14"], index=out.index)
    rsi_min = rsi_series.rolling(window=14, min_periods=14).min()
    rsi_max = rsi_series.rolling(window=14, min_periods=14).max()
    denom = rsi_max - rsi_min
    raw_stoch = np.where(denom > 0, ((rsi_series - rsi_min) / denom) * 100.0, 50.0)
    raw_stoch = np.where(rsi_min.isna() | rsi_max.isna(), np.nan, raw_stoch)
    stoch_k = pd.Series(raw_stoch, index=out.index).rolling(window=3, min_periods=3).mean()
    stoch_d = stoch_k.rolling(window=3, min_periods=3).mean()
    out["stoch_rsi_k"] = stoch_k
    out["stoch_rsi_d"] = stoch_d

    return out


def _derive_summary_signal(latest: pd.Series) -> SummarySignal:
    score = 0
    rsi = latest.get("rsi_14")
    if pd.notna(rsi):
        if rsi < 30:
            score += 2
        elif rsi < 45:
            score += 1
        elif rsi > 70:
            score -= 2
        elif rsi > 55:
            score -= 1

    macd_hist = latest.get("macd_hist")
    if pd.notna(macd_hist):
        if macd_hist > 0:
            score += 1
        elif macd_hist < 0:
            score -= 1

    close = latest.get("close")
    sma20 = latest.get("sma_20")
    sma50 = latest.get("sma_50")
    if pd.notna(close) and pd.notna(sma20):
        score += 1 if close > sma20 else -1
    if pd.notna(sma20) and pd.notna(sma50):
        score += 1 if sma20 > sma50 else -1

    k = latest.get("stoch_rsi_k")
    d = latest.get("stoch_rsi_d")
    if pd.notna(k) and pd.notna(d):
        if k > d and k < 80:
            score += 1
        elif k < d and k > 20:
            score -= 1

    if score >= 3:
        return SummarySignal.STRONG_BUY
    if score >= 1:
        return SummarySignal.BUY
    if score <= -3:
        return SummarySignal.STRONG_SELL
    if score <= -1:
        return SummarySignal.SELL
    return SummarySignal.NEUTRAL


async def compute_and_persist_technicals(
    db: AsyncSession,
    provider: MarketDataProvider,
    symbol: str,
    interval: str = "1d",
    period: str = "1y",
    exchange: str = "NSE",
) -> TechnicalResponseOut:
    # Ensure sufficient bars for SMA50 / MACD / StochRSI when 1d selected
    fetch_period = "1y" if interval == "1d" and period in {"1mo", "3mo"} else period
    inst, candles, _ = await get_ohlcv_candles(
        db=db,
        provider=provider,
        symbol=symbol,
        interval=interval,
        period=fetch_period,
        exchange=exchange,
    )
    if not candles:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return TechnicalResponseOut(
            snapshot=TechnicalSnapshotOut(
                symbol=inst.symbol,
                exchange=inst.exchange.value,
                timeframe=interval,
                computed_at=now,
                latest_close=inst.last_price or Decimal("0.0000"),
                summary_signal=SummarySignal.NEUTRAL.value,
                insufficient_history=True,
            ),
            series=[],
        )

    df = pd.DataFrame(
        [
            {
                "timestamp": c.timestamp,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "volume": int(c.volume),
            }
            for c in candles
        ]
    )
    ind_df = compute_indicators_dataframe(df, interval)
    latest = ind_df.iloc[-1]
    computed_at = latest["timestamp"]
    if isinstance(computed_at, pd.Timestamp):
        computed_at = computed_at.to_pydatetime().replace(tzinfo=None)
    summary = _derive_summary_signal(latest)

    snapshot = TechnicalSnapshotOut(
        symbol=inst.symbol,
        exchange=inst.exchange.value,
        timeframe=interval,
        computed_at=computed_at,
        latest_close=_dec(latest["close"]) or Decimal("0.0000"),
        rsi_14=_dec(latest.get("rsi_14")),
        macd=_dec(latest.get("macd")),
        macd_signal=_dec(latest.get("macd_signal")),
        macd_hist=_dec(latest.get("macd_hist")),
        sma_20=_dec(latest.get("sma_20")),
        sma_50=_dec(latest.get("sma_50")),
        ema_12=_dec(latest.get("ema_12")),
        ema_26=_dec(latest.get("ema_26")),
        bb_upper=_dec(latest.get("bb_upper")),
        bb_middle=_dec(latest.get("bb_middle")),
        bb_lower=_dec(latest.get("bb_lower")),
        atr_14=_dec(latest.get("atr_14")),
        vwap=_dec(latest.get("vwap")),
        stoch_rsi_k=_dec(latest.get("stoch_rsi_k")),
        stoch_rsi_d=_dec(latest.get("stoch_rsi_d")),
        summary_signal=summary.value,
        insufficient_history=len(ind_df) < 20,
    )

    stmt = mysql_insert(TechnicalSignal).values(
        instrument_id=inst.id,
        timeframe=Timeframe(interval),
        computed_at=computed_at,
        rsi_14=snapshot.rsi_14,
        macd=snapshot.macd,
        macd_signal=snapshot.macd_signal,
        macd_hist=snapshot.macd_hist,
        sma_20=snapshot.sma_20,
        sma_50=snapshot.sma_50,
        ema_12=snapshot.ema_12,
        ema_26=snapshot.ema_26,
        bb_upper=snapshot.bb_upper,
        bb_middle=snapshot.bb_middle,
        bb_lower=snapshot.bb_lower,
        atr_14=snapshot.atr_14,
        vwap=snapshot.vwap,
        stoch_rsi_k=snapshot.stoch_rsi_k,
        stoch_rsi_d=snapshot.stoch_rsi_d,
        summary_signal=summary,
    )
    stmt = stmt.on_duplicate_key_update(
        rsi_14=stmt.inserted.rsi_14,
        macd=stmt.inserted.macd,
        macd_signal=stmt.inserted.macd_signal,
        macd_hist=stmt.inserted.macd_hist,
        sma_20=stmt.inserted.sma_20,
        sma_50=stmt.inserted.sma_50,
        ema_12=stmt.inserted.ema_12,
        ema_26=stmt.inserted.ema_26,
        bb_upper=stmt.inserted.bb_upper,
        bb_middle=stmt.inserted.bb_middle,
        bb_lower=stmt.inserted.bb_lower,
        atr_14=stmt.inserted.atr_14,
        vwap=stmt.inserted.vwap,
        stoch_rsi_k=stmt.inserted.stoch_rsi_k,
        stoch_rsi_d=stmt.inserted.stoch_rsi_d,
        summary_signal=stmt.inserted.summary_signal,
    )
    await db.execute(stmt)
    await db.commit()

    series: List[TechnicalSeriesPointOut] = []
    for _, row in ind_df.iterrows():
        ts = row["timestamp"]
        if isinstance(ts, pd.Timestamp):
            ts = ts.to_pydatetime().replace(tzinfo=None)
        series.append(
            TechnicalSeriesPointOut(
                timestamp=ts,
                close=_dec(row["close"]) or Decimal("0.0000"),
                rsi_14=_dec(row.get("rsi_14")),
                macd=_dec(row.get("macd")),
                macd_signal=_dec(row.get("macd_signal")),
                macd_hist=_dec(row.get("macd_hist")),
                sma_20=_dec(row.get("sma_20")),
                sma_50=_dec(row.get("sma_50")),
                ema_12=_dec(row.get("ema_12")),
                ema_26=_dec(row.get("ema_26")),
                bb_upper=_dec(row.get("bb_upper")),
                bb_middle=_dec(row.get("bb_middle")),
                bb_lower=_dec(row.get("bb_lower")),
                atr_14=_dec(row.get("atr_14")),
                vwap=_dec(row.get("vwap")),
                stoch_rsi_k=_dec(row.get("stoch_rsi_k")),
                stoch_rsi_d=_dec(row.get("stoch_rsi_d")),
            )
        )
    return TechnicalResponseOut(snapshot=snapshot, series=series)

