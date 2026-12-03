from decimal import Decimal
import json
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import verify_mysql_connection
from app.core.redis_client import get_redis, quote_cache_key
from app.main import app
from app.models.market import Instrument, OhlcvCandle, TechnicalSignal, Timeframe
from app.models.trading import LedgerEntryType, VirtualAccount, VirtualLedger
from app.providers import get_market_data_provider
from app.services.market_service import fetch_and_persist_quote, get_ohlcv_candles
from app.services.technical_service import compute_and_persist_technicals


@pytest.mark.asyncio
async def test_mysql8_schema_and_live_nse_pipeline(db_session: AsyncSession) -> None:
    version = await verify_mysql_connection()
    assert version.startswith("8.")

    provider = get_market_data_provider()
    await provider.connect()

    for sym in ("RELIANCE", "TCS"):
        quote = await fetch_and_persist_quote(db_session, provider, sym, "NSE")
        assert quote.ltp > Decimal("0")
        assert quote.symbol == sym

        # Confirm Redis cache populated
        redis = get_redis()
        cached_raw = await redis.get(quote_cache_key(sym, "NSE"))
        assert cached_raw is not None
        cached = json.loads(cached_raw)
        assert Decimal(cached["ltp"]) > Decimal("0")

        # Confirm adjusted OHLCV persisted in MySQL
        inst, candles, _ = await get_ohlcv_candles(
            db_session, provider, sym, interval="1d", period="6mo", exchange="NSE"
        )
        assert len(candles) >= 50
        db_count = await db_session.scalar(
            select(func.count(OhlcvCandle.id)).where(
                OhlcvCandle.instrument_id == inst.id,
                OhlcvCandle.timeframe == Timeframe.D1,
            )
        )
        assert db_count >= 50

        # Confirm vectorized technical indicators compute & persist
        tech = await compute_and_persist_technicals(
            db_session, provider, sym, interval="1d", period="1y", exchange="NSE"
        )
        assert tech.snapshot.rsi_14 is not None
        assert tech.snapshot.sma_20 is not None
        assert tech.snapshot.macd is not None
        sig_count = await db_session.scalar(
            select(func.count(TechnicalSignal.id)).where(
                TechnicalSignal.instrument_id == inst.id,
                TechnicalSignal.timeframe == Timeframe.D1,
            )
        )
        assert sig_count >= 1


def test_auth_virtual_account_and_websocket_flow(apply_test_migrations: None) -> None:
    email = f"pillar1_{uuid.uuid4().hex[:8]}@example.com"
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["mysql"]["status"] == "ok"
        assert health.json()["redis"]["status"] == "ok"

        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "StrongPassword#2026",
                "full_name": "Pillar One Tester",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        me = client.get("/api/v1/users/me", headers=headers)
        assert me.status_code == 200
        assert Decimal(me.json()["virtual_account"]["cash_balance"]) == Decimal("100000.0000")

        # Search RELIANCE & TCS live
        search_rel = client.get("/api/v1/stocks/search", params={"q": "RELIANCE"})
        assert search_rel.status_code == 200
        assert any(item["symbol"] == "RELIANCE" for item in search_rel.json())

        # WebSocket market snapshot & concurrent ping/pong check
        with client.websocket_connect("/ws/market/RELIANCE?exchange=NSE") as ws:
            msg = json.loads(ws.receive_text())
            assert msg["type"] in {"snapshot", "status"}
            if msg["type"] == "snapshot":
                assert msg["quote"]["symbol"] == "RELIANCE"
                assert Decimal(msg["quote"]["ltp"]) > Decimal("0")
            ws.send_text("ping")
            pong = json.loads(ws.receive_text())
            assert pong["type"] == "pong"
