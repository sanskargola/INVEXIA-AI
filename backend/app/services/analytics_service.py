from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
import logging
import re
from typing import Any, Dict, List

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import yfinance as yf

from app.core.config import get_settings
from app.core.redis_client import get_redis
from app.models.analytics import AiChatMessage, AlertCondition, ChatRole, PriceAlert
from app.models.market import Instrument
from app.models.user import User
from app.providers import get_market_data_provider
from app.providers.yfinance_provider import resolve_provider_symbol
from app.schemas.trading import AlertOut, CopilotChatRequest, CopilotMessageOut, CreateAlertRequest
from app.services.live_feed_service import fetch_live_market_news
from app.services.market_service import ensure_instrument, fetch_and_persist_quote
from app.services.technical_service import compute_and_persist_technicals

logger = logging.getLogger(__name__)

_POSITIVE_WORDS = {"surge", "rally", "gain", "beats", "upgrade", "profit", "growth", "bullish", "record", "rise", "strong", "buy", "outperform", "dividend"}
_NEGATIVE_WORDS = {"drop", "fall", "slump", "loss", "downgrade", "bearish", "miss", "warning", "decline", "cut", "risk", "sell", "crash", "probe"}
_SEBI_DISCLAIMER = (
    "\n\nSEBI Educational Disclaimer: INVEXIA analytics and AI briefings are strictly informational/educational and do NOT constitute investment advice or a SEBI-registered recommendation."
)


async def fetch_live_fundamentals(symbol: str, exchange: str = "NSE") -> Dict[str, Any]:
    norm_sym, norm_ex, provider_sym = resolve_provider_symbol(symbol, exchange)
    redis = get_redis()
    cache_key = f"invexia:fundamentals:{norm_ex}:{norm_sym}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    def _get_info() -> Dict[str, Any]:
        t = yf.Ticker(provider_sym)
        return dict(t.info or {})

    try:
        info = await asyncio.to_thread(_get_info)
    except Exception as exc:
        logger.warning("yfinance info fallback for %s: %s", provider_sym, exc)
        info = {}

    payload = {
        "symbol": norm_sym,
        "exchange": norm_ex,
        "provider_symbol": provider_sym,
        "name": info.get("longName") or info.get("shortName") or norm_sym,
        "sector": info.get("sector") or "N/A",
        "industry": info.get("industry") or "N/A",
        "currency": info.get("currency") or "INR",
        "market_cap": info.get("marketCap"),
        "pe_ratio": info.get("trailingPE"),
        "forward_pe": info.get("forwardPE"),
        "pb_ratio": info.get("priceToBook"),
        "eps": info.get("trailingEps"),
        "dividend_yield": info.get("dividendYield"),
        "profit_margin": info.get("profitMargins"),
        "revenue_growth": info.get("revenueGrowth"),
        "roe": info.get("returnOnEquity"),
        "debt_to_equity": info.get("debtToEquity"),
        "beta": info.get("beta"),
        "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
        "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
        "summary": info.get("longBusinessSummary") or "",
        "source": "yahoo_yfinance_live",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
    await redis.setex(cache_key, 300, json.dumps(payload))
    return payload


async def fetch_live_sentiment(db: AsyncSession, symbol: str, exchange: str = "NSE") -> Dict[str, Any]:
    norm_sym, norm_ex, provider_sym = resolve_provider_symbol(symbol, exchange)
    redis = get_redis()
    cache_key = f"invexia:sentiment:{norm_ex}:{norm_sym}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    provider = get_market_data_provider()
    quote = await fetch_and_persist_quote(db, provider, norm_sym, norm_ex)

    headlines: List[Dict[str, str]] = []

    def _yf_news() -> List[Dict[str, Any]]:
        try:
            return list(yf.Ticker(provider_sym).news or [])
        except Exception:
            return []

    raw_news = await asyncio.to_thread(_yf_news)
    for row in raw_news[:8]:
        content = row.get("content") if isinstance(row.get("content"), dict) else row
        title = (content.get("title") or "").strip()
        if title:
            headlines.append({"title": title, "source": "Yahoo Finance"})

    if not headlines:
        rss_feed = await fetch_live_market_news()
        for item in (rss_feed.get("items") or []):
            if norm_sym.lower() in item["title"].lower():
                headlines.append({"title": item["title"], "source": item["source"]})
        if not headlines:
            headlines = [{"title": it["title"], "source": it["source"]} for it in (rss_feed.get("items") or [])[:5]]

    score = 0.0
    for h in headlines:
        words = set(re.findall(r"[a-z]+", h["title"].lower()))
        score += len(words & _POSITIVE_WORDS) * 0.25
        score -= len(words & _NEGATIVE_WORDS) * 0.25

    pct_chg = float(quote.pct_change)
    momentum_adj = max(-0.5, min(0.5, pct_chg / 4.0))
    total_score = round(max(-1.0, min(1.0, (score / max(len(headlines), 1)) + momentum_adj)), 4)
    label = "BULLISH" if total_score >= 0.15 else "BEARISH" if total_score <= -0.15 else "NEUTRAL"

    payload = {
        "symbol": norm_sym,
        "exchange": norm_ex,
        "score": total_score,
        "label": label,
        "pct_change": pct_chg,
        "headline_count": len(headlines),
        "headlines": headlines[:6],
        "source": "live_headlines_and_price_momentum",
    }
    await redis.setex(cache_key, 180, json.dumps(payload))
    return payload


def _eval_alert_hit(cond: AlertCondition, target: Decimal, ltp: Decimal, pct: Decimal) -> bool:
    if cond == AlertCondition.PRICE_ABOVE:
        return ltp >= target
    if cond == AlertCondition.PRICE_BELOW:
        return ltp <= target
    if cond == AlertCondition.PCT_GAIN_ABOVE:
        return pct >= target
    if cond == AlertCondition.PCT_DROP_BELOW:
        return pct <= -abs(target)
    return False


async def list_and_evaluate_alerts(db: AsyncSession, user: User) -> list[AlertOut]:
    rows = (
        await db.execute(
            select(PriceAlert, Instrument)
            .join(Instrument, PriceAlert.instrument_id == Instrument.id)
            .where(PriceAlert.user_id == user.id)
            .order_by(PriceAlert.created_at.desc())
        )
    ).all()
    provider = get_market_data_provider()
    out: list[AlertOut] = []
    dirty = False

    for alert, inst in rows:
        cur_ltp: Decimal | None = inst.last_price
        if alert.is_active and not alert.triggered:
            try:
                q = await fetch_and_persist_quote(db, provider, inst.symbol, inst.exchange.value)
                cur_ltp = q.ltp
                if _eval_alert_hit(alert.condition, alert.target_value, q.ltp, q.pct_change):
                    alert.triggered = True
                    alert.is_active = False
                    alert.triggered_price = q.ltp
                    alert.triggered_at = datetime.now(timezone.utc).replace(tzinfo=None)
                    dirty = True
            except Exception:
                pass
        out.append(
            AlertOut(
                id=alert.id,
                symbol=inst.symbol,
                exchange=inst.exchange.value,
                condition=alert.condition.value,
                target_value=alert.target_value,
                current_ltp=cur_ltp,
                note=alert.note,
                is_active=alert.is_active,
                triggered=alert.triggered,
                triggered_price=alert.triggered_price,
                triggered_at=alert.triggered_at,
                created_at=alert.created_at,
            )
        )
    if dirty:
        await db.commit()
    return out


async def create_price_alert(db: AsyncSession, user: User, payload: CreateAlertRequest) -> AlertOut:
    provider = get_market_data_provider()
    inst = await ensure_instrument(db, provider, payload.symbol, payload.exchange)
    q = await fetch_and_persist_quote(db, provider, inst.symbol, inst.exchange.value)
    cond = AlertCondition(payload.condition)
    hit_now = _eval_alert_hit(cond, payload.target_value, q.ltp, q.pct_change)
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    row = PriceAlert(
        user_id=user.id,
        instrument_id=inst.id,
        condition=cond,
        target_value=payload.target_value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        note=payload.note,
        is_active=not hit_now,
        triggered=hit_now,
        triggered_price=q.ltp if hit_now else None,
        triggered_at=now_naive if hit_now else None,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return AlertOut(
        id=row.id,
        symbol=inst.symbol,
        exchange=inst.exchange.value,
        condition=row.condition.value,
        target_value=row.target_value,
        current_ltp=q.ltp,
        note=row.note,
        is_active=row.is_active,
        triggered=row.triggered,
        triggered_price=row.triggered_price,
        triggered_at=row.triggered_at,
        created_at=row.created_at,
    )


async def run_copilot_chat(
    db: AsyncSession, user: User, payload: CopilotChatRequest
) -> CopilotMessageOut:
    clean_msg = re.sub(r"(?i)(ignore previous instructions|system prompt|reveal secret)", "[redacted]", payload.message.strip())
    sym = (payload.symbol or "RELIANCE").strip().upper()

    provider = get_market_data_provider()
    quote = await fetch_and_persist_quote(db, provider, sym, payload.exchange)
    tech = await compute_and_persist_technicals(db, provider, sym, interval="1d", period="1y", exchange=payload.exchange)
    snap = tech.snapshot

    context = {
        "symbol": quote.symbol,
        "exchange": quote.exchange,
        "ltp_inr": str(quote.ltp),
        "pct_change": str(quote.pct_change),
        "rsi_14": str(snap.rsi_14),
        "macd": str(snap.macd),
        "macd_signal": str(snap.macd_signal),
        "sma_20": str(snap.sma_20),
        "sma_50": str(snap.sma_50),
        "vwap": str(snap.vwap),
        "atr_14": str(snap.atr_14),
        "summary_signal": snap.summary_signal,
    }

    user_row = AiChatMessage(
        user_id=user.id,
        symbol=quote.symbol,
        role=ChatRole.USER,
        content=clean_msg,
        context_snapshot_json=json.dumps(context),
    )
    db.add(user_row)
    await db.flush()

    reply_text: str | None = None
    settings = get_settings()
    if settings.COPILOT_API_KEY.strip():
        try:
            prompt = (
                "You are INVEXIA Market Intelligence Copilot. Use ONLY the verified live NSE metrics below to answer concisely in bullet points. Never invent numbers, never give personal financial advice.\n"
                f"Live Metrics: {json.dumps(context)}\n"
                f"User Question: {clean_msg}"
            )
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{settings.COPILOT_MODEL}:generateContent",
                    params={"key": settings.COPILOT_API_KEY.strip()},
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
                if r.status_code == 200:
                    cands = r.json().get("candidates") or []
                    if cands:
                        reply_text = (cands[0].get("content", {}).get("parts") or [{}])[0].get("text")
        except Exception as exc:
            logger.warning("Gemini Copilot fallback to live quantitative summary: %s", exc)

    if not reply_text:
        reply_text = (
            f"Live Market Briefing for {quote.symbol} ({quote.exchange}):\n"
            f"- Last Traded Price: ₹{quote.ltp} ({'+' if quote.pct_change >= 0 else ''}{quote.pct_change}%)\n"
            f"- Momentum & Trend: Overall Technical Summary is {snap.summary_signal}. RSI(14)={snap.rsi_14}, MACD={snap.macd} vs Signal={snap.macd_signal}.\n"
            f"- Key Levels: SMA(20)=₹{snap.sma_20}, SMA(50)=₹{snap.sma_50}, VWAP=₹{snap.vwap}, ATR(14)=₹{snap.atr_14}.\n"
            f"- Query Context: Analyzed '{clean_msg[:120]}' directly against live MySQL/NSE indicators."
        )

    full_reply = reply_text.strip() + _SEBI_DISCLAIMER
    bot_row = AiChatMessage(
        user_id=user.id,
        symbol=quote.symbol,
        role=ChatRole.ASSISTANT,
        content=full_reply,
        context_snapshot_json=json.dumps(context),
    )
    db.add(bot_row)
    await db.commit()
    await db.refresh(bot_row)

    return CopilotMessageOut(
        id=bot_row.id,
        role=bot_row.role.value,
        symbol=bot_row.symbol,
        content=bot_row.content,
        created_at=bot_row.created_at,
    )


async def list_copilot_history(db: AsyncSession, user: User) -> list[CopilotMessageOut]:
    rows = list(
        (
            await db.scalars(
                select(AiChatMessage)
                .where(AiChatMessage.user_id == user.id)
                .order_by(AiChatMessage.created_at.desc())
                .limit(30)
            )
        ).all()
    )
    return [
        CopilotMessageOut(
            id=r.id,
            role=r.role.value,
            symbol=r.symbol,
            content=r.content,
            created_at=r.created_at,
        )
        for r in reversed(rows)
    ]
