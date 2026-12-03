import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.database import AsyncSessionLocal
from app.core.market_hours import MarketStatus, get_market_session_status
from app.providers import get_market_data_provider
from app.providers.yfinance_provider import resolve_provider_symbol
from app.services.market_service import fetch_and_persist_quote, to_market_status_out
from app.ws.manager import ws_manager

router = APIRouter(tags=["WebSockets"])


@router.websocket("/ws/market/{symbol}")
async def market_ws(websocket: WebSocket, symbol: str, exchange: str = "NSE"):
    norm_sym, norm_ex, _ = resolve_provider_symbol(symbol, exchange)
    await ws_manager.connect_market(norm_sym, websocket)
    provider = get_market_data_provider()

    try:
        async with AsyncSessionLocal() as db:
            quote = await fetch_and_persist_quote(db, provider, norm_sym, norm_ex)
        await websocket.send_text(
            json.dumps(
                {
                    "type": "snapshot",
                    "quote": quote.model_dump(mode="json"),
                }
            )
        )
    except WebSocketDisconnect:
        ws_manager.disconnect_market(norm_sym, websocket)
        return
    except Exception as exc:
        try:
            await websocket.send_text(
                json.dumps(
                    {
                        "type": "status",
                        "market_status": to_market_status_out(
                            get_market_session_status()
                        ).model_dump(mode="json"),
                        "error": str(exc),
                    }
                )
            )
        except Exception:
            ws_manager.disconnect_market(norm_sym, websocket)
            return

    stop_event = asyncio.Event()

    async def _receive_loop() -> None:
        try:
            while not stop_event.is_set():
                msg = await websocket.receive_text()
                if msg == "ping" and not stop_event.is_set():
                    try:
                        await websocket.send_text(json.dumps({"type": "pong"}))
                    except Exception:
                        stop_event.set()
        except WebSocketDisconnect:
            stop_event.set()
        except Exception:
            stop_event.set()

    async def _push_loop() -> None:
        try:
            while not stop_event.is_set():
                session = get_market_session_status()
                interval_sec = (
                    5.0 if session.status in {MarketStatus.PRE_OPEN, MarketStatus.LIVE} else 15.0
                )
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=interval_sec)
                    break
                except asyncio.TimeoutError:
                    pass

                if stop_event.is_set():
                    break

                session = get_market_session_status()
                payload: dict = {
                    "type": "heartbeat",
                    "market_status": to_market_status_out(session).model_dump(mode="json"),
                }
                if session.status in {MarketStatus.PRE_OPEN, MarketStatus.LIVE}:
                    try:
                        async with AsyncSessionLocal() as db:
                            quote = await fetch_and_persist_quote(db, provider, norm_sym, norm_ex)
                        payload = {
                            "type": "tick",
                            "quote": quote.model_dump(mode="json"),
                        }
                    except Exception:
                        pass
                if stop_event.is_set():
                    break
                try:
                    await websocket.send_text(json.dumps(payload))
                except WebSocketDisconnect:
                    stop_event.set()
                    break
        except Exception:
            stop_event.set()

    try:
        await asyncio.gather(_receive_loop(), _push_loop())
    finally:
        ws_manager.disconnect_market(norm_sym, websocket)

