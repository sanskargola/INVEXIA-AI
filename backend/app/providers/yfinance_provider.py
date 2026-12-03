import asyncio
from collections import deque
import csv
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import io
import json
import logging
import os
from pathlib import Path
import shutil
import tempfile
from typing import Callable, Deque, List, TypeVar

import certifi
import httpx
import pandas as pd
import yfinance as yf


def _ensure_ascii_ca_bundle() -> None:
    """Copy certifi CA bundle to an ASCII path if repo path contains non-ASCII chars (libcurl Windows bug)."""
    try:
        src = certifi.where()
        if not src.isascii():
            dest = Path(tempfile.gettempdir()) / "invexia_cacert.pem"
            if str(dest).isascii():
                if not dest.exists() or dest.stat().st_size != Path(src).stat().st_size:
                    shutil.copyfile(src, dest)
                os.environ.setdefault("CURL_CA_BUNDLE", str(dest))
                os.environ.setdefault("SSL_CERT_FILE", str(dest))
    except Exception:
        pass


_ensure_ascii_ca_bundle()

from app.core.config import get_settings
from app.core.redis_client import candle_cache_key, get_redis, quote_cache_key
from app.providers.base import CandleDTO, InstrumentDTO, MarketDataProvider, QuoteDTO

logger = logging.getLogger(__name__)
T = TypeVar("T")

INDEX_ALIAS_MAP = {
    "NIFTY": ("NIFTY 50", "^NSEI", "INDEX"),
    "NIFTY50": ("NIFTY 50", "^NSEI", "INDEX"),
    "NIFTY 50": ("NIFTY 50", "^NSEI", "INDEX"),
    "^NSEI": ("NIFTY 50", "^NSEI", "INDEX"),
    "SENSEX": ("BSE SENSEX", "^BSESN", "INDEX"),
    "^BSESN": ("BSE SENSEX", "^BSESN", "INDEX"),
    "BANKNIFTY": ("NIFTY BANK", "^NSEBANK", "INDEX"),
    "NIFTY BANK": ("NIFTY BANK", "^NSEBANK", "INDEX"),
    "^NSEBANK": ("NIFTY BANK", "^NSEBANK", "INDEX"),
}

EQUITY_SYMBOL_ALIASES = {
    "TATAMOTORS": "TMPV",
    "ZOMATO": "ETERNAL",
}

INTRADAY_PERIOD_CAP = {
    "1m": "5d",
    "5m": "60d",
    "15m": "60d",
    "1h": "730d",
}


def _d4(value: float | int | Decimal | None, fallback: str = "0.0000") -> Decimal:
    if value is None or pd.isna(value):
        return Decimal(fallback)
    return Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _d6(value: float | int | Decimal | None, fallback: str = "1.000000") -> Decimal:
    if value is None or pd.isna(value):
        return Decimal(fallback)
    return Decimal(str(value)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def resolve_provider_symbol(symbol: str, exchange: str = "NSE") -> tuple[str, str, str]:
    clean = symbol.strip().upper()
    if clean in INDEX_ALIAS_MAP:
        name, prov, ex = INDEX_ALIAS_MAP[clean]
        return clean if not clean.startswith("^") else name.replace(" ", ""), ex, prov
    if clean.endswith(".NS"):
        base = EQUITY_SYMBOL_ALIASES.get(clean[:-3], clean[:-3])
        return base, "NSE", f"{base}.NS"
    if clean.endswith(".BO"):
        base = EQUITY_SYMBOL_ALIASES.get(clean[:-3], clean[:-3])
        return base, "BSE", f"{base}.BO"
    if clean.startswith("^"):
        return clean, "INDEX", clean
    clean = EQUITY_SYMBOL_ALIASES.get(clean, clean)
    suffix = ".BO" if exchange.upper() == "BSE" else ".NS"
    return clean, exchange.upper(), f"{clean}{suffix}"


class YFinanceMarketDataProvider(MarketDataProvider):
    """Live NSE/BSE market adapter using yfinance + NSE equity master sync."""

    name = "yfinance"

    def __init__(self) -> None:
        self._settings = get_settings()
        self._subscribed: set[str] = set()
        self._lock = asyncio.Lock()
        self._request_timestamps: Deque[float] = deque()

    async def connect(self) -> None:
        return None

    async def disconnect(self) -> None:
        return None

    async def subscribe(self, symbols: List[str]) -> None:
        for sym in symbols:
            if sym.strip():
                self._subscribed.add(sym.strip().upper())

    async def _throttle(self) -> None:
        max_per_min = max(1, self._settings.YFINANCE_MAX_REQUESTS_PER_MIN)
        loop = asyncio.get_running_loop()
        async with self._lock:
            now = loop.time()
            while self._request_timestamps and now - self._request_timestamps[0] >= 60.0:
                self._request_timestamps.popleft()
            if len(self._request_timestamps) >= max_per_min:
                wait_for = 60.0 - (now - self._request_timestamps[0]) + 0.05
                if wait_for > 0:
                    await asyncio.sleep(wait_for)
            self._request_timestamps.append(loop.time())

    async def _with_retry(self, fn: Callable[[], T], attempts: int = 3) -> T:
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                await self._throttle()
                return await asyncio.to_thread(fn)
            except Exception as exc:
                last_exc = exc
                if attempt < attempts - 1:
                    await asyncio.sleep(0.5 * (2**attempt))
        assert last_exc is not None
        raise last_exc

    async def get_live_quote(self, symbol: str, exchange: str = "NSE") -> QuoteDTO:
        norm_sym, norm_ex, prov_sym = resolve_provider_symbol(symbol, exchange)
        redis = get_redis()
        cache_key = quote_cache_key(norm_sym, norm_ex)
        cached = await redis.get(cache_key)
        if cached:
            data = json.loads(cached)
            return QuoteDTO(
                symbol=data["symbol"],
                exchange=data["exchange"],
                provider_symbol=data["provider_symbol"],
                company_name=data["company_name"],
                ltp=Decimal(data["ltp"]),
                prev_close=Decimal(data["prev_close"]),
                change=Decimal(data["change"]),
                pct_change=Decimal(data["pct_change"]),
                open=Decimal(data["open"]),
                high=Decimal(data["high"]),
                low=Decimal(data["low"]),
                volume=int(data["volume"]),
                timestamp=datetime.fromisoformat(data["timestamp"]),
                source=data["source"],
            )

        def _fetch() -> QuoteDTO:
            ticker = yf.Ticker(prov_sym)
            ltp = prev_close = day_open = day_high = day_low = volume = None
            try:
                fi = getattr(ticker, "fast_info", None)
                if fi is not None:
                    ltp = getattr(fi, "last_price", None)
                    prev_close = getattr(fi, "previous_close", None)
                    day_open = getattr(fi, "open", None)
                    day_high = getattr(fi, "day_high", None)
                    day_low = getattr(fi, "day_low", None)
                    volume = getattr(fi, "last_volume", None)
            except Exception:
                pass

            hist = None
            try:
                hist = ticker.history(period="5d", interval="1d", auto_adjust=False)
                if hist is None or hist.empty:
                    hist = ticker.history(period="5d", interval="1m", auto_adjust=False)
            except Exception:
                hist = None

            if hist is None or hist.empty:
                # Direct Yahoo Chart v8 fallback via httpx (pure Python SSL)
                r = httpx.get(
                    f"https://query1.finance.yahoo.com/v8/finance/chart/{prov_sym}",
                    params={"range": "5d", "interval": "1d"},
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=10.0,
                )
                r.raise_for_status()
                result = (r.json().get("chart", {}).get("result") or [None])[0]
                if result:
                    meta = result.get("meta", {})
                    ltp = meta.get("regularMarketPrice") or ltp
                    prev_close = meta.get("chartPreviousClose") or meta.get("previousClose") or prev_close
                    day_open = meta.get("regularMarketOpen") or day_open
                    day_high = meta.get("regularMarketDayHigh") or day_high
                    day_low = meta.get("regularMarketDayLow") or day_low
                    volume = meta.get("regularMarketVolume") or volume
                    q_arr = (result.get("indicators", {}).get("quote") or [{}])[0]
                    closes = [c for c in (q_arr.get("close") or []) if c is not None]
                    opens = [o for o in (q_arr.get("open") or []) if o is not None]
                    highs = [h for h in (q_arr.get("high") or []) if h is not None]
                    lows = [l for l in (q_arr.get("low") or []) if l is not None]
                    vols = [v for v in (q_arr.get("volume") or []) if v is not None]
                    if ltp is None and closes:
                        ltp = closes[-1]
                    if prev_close is None and len(closes) >= 2:
                        prev_close = closes[-2]
                    if day_open is None and opens:
                        day_open = opens[-1]
                    if day_high is None and highs:
                        day_high = highs[-1]
                    if day_low is None and lows:
                        day_low = lows[-1]
                    if volume is None and vols:
                        volume = vols[-1]
                    ts_list = result.get("timestamp") or []
                    ts = (
                        datetime.fromtimestamp(ts_list[-1], tz=timezone.utc).replace(tzinfo=None)
                        if ts_list
                        else datetime.now(timezone.utc).replace(tzinfo=None)
                    )
                else:
                    ts = datetime.now(timezone.utc).replace(tzinfo=None)
            elif hist is not None and not hist.empty:
                latest_row = hist.iloc[-1]
                prev_row = hist.iloc[-2] if len(hist) >= 2 else latest_row
                if ltp is None or pd.isna(ltp):
                    ltp = float(latest_row["Close"])
                if prev_close is None or pd.isna(prev_close):
                    prev_close = float(prev_row["Close"])
                if day_open is None or pd.isna(day_open):
                    day_open = float(latest_row["Open"])
                if day_high is None or pd.isna(day_high):
                    day_high = float(latest_row["High"])
                if day_low is None or pd.isna(day_low):
                    day_low = float(latest_row["Low"])
                if volume is None or pd.isna(volume):
                    volume = int(latest_row.get("Volume", 0) or 0)
                idx_ts = hist.index[-1]
                ts = (
                    idx_ts.tz_convert(timezone.utc).to_pydatetime().replace(tzinfo=None)
                    if getattr(idx_ts, "tzinfo", None) is not None
                    else idx_ts.to_pydatetime()
                )
            else:
                ts = datetime.now(timezone.utc).replace(tzinfo=None)

            if ltp is None or pd.isna(ltp):
                raise ValueError(f"No live market quote returned for {prov_sym}.")

            ltp_d = _d4(ltp)
            prev_d = _d4(prev_close, str(ltp_d))
            change_d = (ltp_d - prev_d).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            pct_d = (
                ((change_d / prev_d) * Decimal("100")).quantize(
                    Decimal("0.0001"), rounding=ROUND_HALF_UP
                )
                if prev_d > 0
                else Decimal("0.0000")
            )

            company_name = INDEX_ALIAS_MAP.get(symbol.strip().upper(), (norm_sym,))[0]
            try:
                info = ticker.info or {}
                company_name = info.get("longName") or info.get("shortName") or company_name
            except Exception:
                pass

            return QuoteDTO(
                symbol=norm_sym,
                exchange=norm_ex,
                provider_symbol=prov_sym,
                company_name=str(company_name)[:200],
                ltp=ltp_d,
                prev_close=prev_d,
                change=change_d,
                pct_change=pct_d,
                open=_d4(day_open, str(ltp_d)),
                high=_d4(day_high, str(ltp_d)),
                low=_d4(day_low, str(ltp_d)),
                volume=max(0, int(volume or 0)),
                timestamp=ts,
                source=self.name,
            )

        quote = await self._with_retry(_fetch)
        payload = {
            "symbol": quote.symbol,
            "exchange": quote.exchange,
            "provider_symbol": quote.provider_symbol,
            "company_name": quote.company_name,
            "ltp": str(quote.ltp),
            "prev_close": str(quote.prev_close),
            "change": str(quote.change),
            "pct_change": str(quote.pct_change),
            "open": str(quote.open),
            "high": str(quote.high),
            "low": str(quote.low),
            "volume": quote.volume,
            "timestamp": quote.timestamp.isoformat(),
            "source": quote.source,
        }
        await redis.setex(cache_key, self._settings.QUOTE_CACHE_TTL_SECONDS, json.dumps(payload))
        return quote

    async def get_historical_ohlcv(
        self,
        symbol: str,
        interval: str = "1d",
        period: str = "1y",
        start: datetime | None = None,
        end: datetime | None = None,
        exchange: str = "NSE",
    ) -> List[CandleDTO]:
        norm_sym, _, prov_sym = resolve_provider_symbol(symbol, exchange)
        effective_period = period
        if interval in INTRADAY_PERIOD_CAP and start is None:
            # Clamp unsupported long periods for Yahoo intraday feeds
            cap = INTRADAY_PERIOD_CAP[interval]
            if interval == "1m" and period not in {"1d", "5d", "7d"}:
                effective_period = cap
            elif interval in {"5m", "15m"} and period not in {"1d", "5d", "1mo", "60d"}:
                effective_period = cap
            elif interval == "1h" and period in {"5y", "10y", "max"}:
                effective_period = cap

        redis = get_redis()
        c_key = candle_cache_key(prov_sym, interval, f"{effective_period}:{start}:{end}")
        if start is None and end is None:
            cached = await redis.get(c_key)
            if cached:
                rows = json.loads(cached)
                return [
                    CandleDTO(
                        timestamp=datetime.fromisoformat(r["timestamp"]),
                        open=Decimal(r["open"]),
                        high=Decimal(r["high"]),
                        low=Decimal(r["low"]),
                        close=Decimal(r["close"]),
                        adj_close=Decimal(r["adj_close"]),
                        adj_factor=Decimal(r["adj_factor"]),
                        volume=int(r["volume"]),
                        source=r["source"],
                    )
                    for r in rows
                ]

        def _fetch() -> List[CandleDTO]:
            ticker = yf.Ticker(prov_sym)
            df = None
            try:
                if start is not None:
                    df = ticker.history(
                        start=start,
                        end=end,
                        interval=interval,
                        auto_adjust=False,
                        actions=False,
                    )
                else:
                    df = ticker.history(
                        period=effective_period,
                        interval=interval,
                        auto_adjust=False,
                        actions=False,
                    )
            except Exception:
                df = None

            if df is None or df.empty:
                # Direct Yahoo Chart v8 fallback via httpx
                params: dict = {"interval": interval}
                if start is not None:
                    params["period1"] = int(start.replace(tzinfo=timezone.utc).timestamp())
                    params["period2"] = int((end or datetime.now(timezone.utc)).replace(tzinfo=timezone.utc).timestamp())
                else:
                    params["range"] = effective_period
                r = httpx.get(
                    f"https://query1.finance.yahoo.com/v8/finance/chart/{prov_sym}",
                    params=params,
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=15.0,
                )
                r.raise_for_status()
                result = (r.json().get("chart", {}).get("result") or [None])[0]
                if not result:
                    return []
                ts_arr = result.get("timestamp") or []
                q_arr = (result.get("indicators", {}).get("quote") or [{}])[0]
                adj_arr = (result.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose")
                rows = []
                for i, ts_val in enumerate(ts_arr):
                    o = (q_arr.get("open") or [None] * len(ts_arr))[i]
                    h = (q_arr.get("high") or [None] * len(ts_arr))[i]
                    l = (q_arr.get("low") or [None] * len(ts_arr))[i]
                    c = (q_arr.get("close") or [None] * len(ts_arr))[i]
                    v = (q_arr.get("volume") or [0] * len(ts_arr))[i]
                    ac = adj_arr[i] if adj_arr and i < len(adj_arr) else c
                    if None in (o, h, l, c):
                        continue
                    rows.append(
                        {
                            "timestamp": datetime.fromtimestamp(ts_val, tz=timezone.utc).replace(tzinfo=None),
                            "Open": o,
                            "High": h,
                            "Low": l,
                            "Close": c,
                            "Adj Close": ac if ac is not None else c,
                            "Volume": v or 0,
                        }
                    )
                if not rows:
                    return []
                df = pd.DataFrame(rows).set_index("timestamp")

            df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
            candles: List[CandleDTO] = []
            for idx, row in df.iterrows():
                raw_close = float(row["Close"])
                if raw_close <= 0:
                    continue
                adj_close_val = float(row["Adj Close"]) if "Adj Close" in df.columns and pd.notna(row["Adj Close"]) else raw_close
                factor = adj_close_val / raw_close if raw_close > 0 else 1.0
                if factor <= 0 or pd.isna(factor):
                    factor = 1.0

                adj_open = float(row["Open"]) * factor
                adj_high = float(row["High"]) * factor
                adj_low = float(row["Low"]) * factor
                adj_close = raw_close * factor
                raw_vol = int(row["Volume"]) if pd.notna(row.get("Volume", 0)) else 0
                adj_vol = max(0, int(round(raw_vol / factor))) if factor > 0 else raw_vol

                ts = (
                    idx.tz_convert(timezone.utc).to_pydatetime().replace(tzinfo=None)
                    if getattr(idx, "tzinfo", None) is not None
                    else idx.to_pydatetime().replace(tzinfo=None)
                )
                candles.append(
                    CandleDTO(
                        timestamp=ts,
                        open=_d4(adj_open),
                        high=_d4(adj_high),
                        low=_d4(adj_low),
                        close=_d4(adj_close),
                        adj_close=_d4(adj_close_val),
                        adj_factor=_d6(factor),
                        volume=adj_vol,
                        source=self.name,
                    )
                )
            return candles

        candles = await self._with_retry(_fetch)
        if start is None and end is None and candles:
            serializable = [
                {
                    "timestamp": c.timestamp.isoformat(),
                    "open": str(c.open),
                    "high": str(c.high),
                    "low": str(c.low),
                    "close": str(c.close),
                    "adj_close": str(c.adj_close),
                    "adj_factor": str(c.adj_factor),
                    "volume": c.volume,
                    "source": c.source,
                }
                for c in candles
            ]
            await redis.setex(
                c_key, self._settings.CANDLE_CACHE_TTL_SECONDS, json.dumps(serializable)
            )
        return candles

    async def sync_instruments(self) -> List[InstrumentDTO]:
        """Download live NSE EQUITY_L.csv master + major Indian indices."""
        instruments: List[InstrumentDTO] = [
            InstrumentDTO(
                symbol="NIFTY50",
                exchange="INDEX",
                provider_symbol="^NSEI",
                company_name="NIFTY 50 Index",
                instrument_type="INDEX",
            ),
            InstrumentDTO(
                symbol="SENSEX",
                exchange="INDEX",
                provider_symbol="^BSESN",
                company_name="BSE SENSEX Index",
                instrument_type="INDEX",
            ),
            InstrumentDTO(
                symbol="BANKNIFTY",
                exchange="INDEX",
                provider_symbol="^NSEBANK",
                company_name="NIFTY BANK Index",
                instrument_type="INDEX",
            ),
        ]

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/csv,application/xhtml+xml,*/*",
            "Referer": "https://www.nseindia.com/",
        }
        url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
        try:
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                resp = await client.get(url, headers=headers)
                resp.raise_for_status()
                reader = csv.DictReader(io.StringIO(resp.text))
                for row in reader:
                    clean_row = {k.strip().upper(): (v or "").strip() for k, v in row.items() if k}
                    sym = clean_row.get("SYMBOL", "").upper()
                    name = clean_row.get("NAME OF COMPANY", "")
                    isin = clean_row.get("ISIN NUMBER", "") or None
                    series = clean_row.get("SERIES", "EQ").upper()
                    if not sym or not name or series not in {"EQ", "BE", "BZ"}:
                        continue
                    instruments.append(
                        InstrumentDTO(
                            symbol=sym[:32],
                            exchange="NSE",
                            provider_symbol=f"{sym}.NS"[:40],
                            company_name=name[:200],
                            isin=isin[:16] if isin else None,
                            instrument_type="EQUITY",
                        )
                    )
        except Exception as exc:
            logger.warning("NSE EQUITY_L.csv fetch failed (%s); resolving default tickers live.", exc)
            for sym in self._settings.default_symbols_list:
                try:
                    q = await self.get_live_quote(sym, "NSE")
                    instruments.append(
                        InstrumentDTO(
                            symbol=q.symbol,
                            exchange=q.exchange,
                            provider_symbol=q.provider_symbol,
                            company_name=q.company_name,
                            instrument_type="EQUITY",
                        )
                    )
                except Exception as inner_exc:
                    logger.warning("Failed live fallback resolve for %s: %s", sym, inner_exc)

        return instruments

    async def search_remote(self, query: str) -> List[InstrumentDTO]:
        clean = query.strip()
        if not clean:
            return []
        url = "https://query2.finance.yahoo.com/v1/finance/search"
        params = {"q": clean, "quotesCount": 12, "newsCount": 0}
        headers = {"User-Agent": "Mozilla/5.0"}
        results: List[InstrumentDTO] = []
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, params=params, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                for item in data.get("quotes", []):
                    prov_sym = str(item.get("symbol", "")).upper()
                    if not (prov_sym.endswith(".NS") or prov_sym.endswith(".BO") or prov_sym in {"^NSEI", "^BSESN", "^NSEBANK"}):
                        continue
                    if prov_sym.endswith(".NS"):
                        ex = "NSE"
                        base_sym = prov_sym[:-3]
                        itype = "EQUITY"
                    elif prov_sym.endswith(".BO"):
                        ex = "BSE"
                        base_sym = prov_sym[:-3]
                        itype = "EQUITY"
                    else:
                        ex = "INDEX"
                        base_sym = INDEX_ALIAS_MAP.get(prov_sym, (prov_sym,))[0].replace(" ", "")
                        if prov_sym == "^BSESN":
                            base_sym = "SENSEX"
                        elif prov_sym == "^NSEI":
                            base_sym = "NIFTY50"
                        elif prov_sym == "^NSEBANK":
                            base_sym = "BANKNIFTY"
                        itype = "INDEX"
                    name = item.get("longname") or item.get("shortname") or base_sym
                    results.append(
                        InstrumentDTO(
                            symbol=base_sym[:32],
                            exchange=ex,
                            provider_symbol=prov_sym[:40],
                            company_name=str(name)[:200],
                            sector=item.get("sector"),
                            instrument_type=itype,
                        )
                    )
        except Exception as exc:
            logger.warning("Remote Yahoo search failed for '%s': %s", clean, exc)

        # Direct ticker probe if query looks like an exact NSE symbol
        if not results and clean.replace("&", "").replace("-", "").isalnum():
            try:
                quote = await self.get_live_quote(clean.upper(), "NSE")
                results.append(
                    InstrumentDTO(
                        symbol=quote.symbol,
                        exchange=quote.exchange,
                        provider_symbol=quote.provider_symbol,
                        company_name=quote.company_name,
                        instrument_type="EQUITY",
                    )
                )
            except Exception:
                pass
        return results
