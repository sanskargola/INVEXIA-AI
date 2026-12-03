import asyncio
from collections import defaultdict
import json
import logging
from typing import Dict, Set

from fastapi import WebSocket

from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages market and user portfolio WebSocket rooms backed by Redis Pub/Sub."""

    def __init__(self) -> None:
        self._market_rooms: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._portfolio_rooms: Dict[int, Set[WebSocket]] = defaultdict(set)
        self._listener_task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def connect_market(self, symbol: str, ws: WebSocket) -> None:
        await ws.accept()
        self._market_rooms[symbol.upper()].add(ws)

    def disconnect_market(self, symbol: str, ws: WebSocket) -> None:
        key = symbol.upper()
        self._market_rooms[key].discard(ws)
        if not self._market_rooms[key]:
            self._market_rooms.pop(key, None)

    async def connect_portfolio(self, user_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._portfolio_rooms[user_id].add(ws)

    def disconnect_portfolio(self, user_id: int, ws: WebSocket) -> None:
        self._portfolio_rooms[user_id].discard(ws)
        if not self._portfolio_rooms[user_id]:
            self._portfolio_rooms.pop(user_id, None)

    async def broadcast_market(self, symbol: str, payload: dict) -> None:
        sockets = list(self._market_rooms.get(symbol.upper(), set()))
        if not sockets:
            return
        message = json.dumps(payload, default=str)
        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect_market(symbol, ws)

    async def broadcast_portfolio(self, user_id: int, payload: dict) -> None:
        sockets = list(self._portfolio_rooms.get(user_id, set()))
        if not sockets:
            return
        message = json.dumps(payload, default=str)
        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect_portfolio(user_id, ws)

    async def _pubsub_loop(self) -> None:
        redis = get_redis()
        pubsub = redis.pubsub()
        await pubsub.psubscribe("invexia:tick:*", "invexia:candle:*", "invexia:portfolio:*")
        try:
            while not self._stop_event.is_set():
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if not msg or msg.get("type") != "pmessage":
                    await asyncio.sleep(0.05)
                    continue
                channel = str(msg.get("channel", ""))
                raw_data = msg.get("data")
                if not raw_data:
                    continue
                try:
                    data = json.loads(raw_data)
                except json.JSONDecodeError:
                    continue

                if channel.startswith("invexia:tick:"):
                    symbol = channel.split(":", 2)[2]
                    await self.broadcast_market(symbol, data)
                elif channel.startswith("invexia:candle:"):
                    parts = channel.split(":")
                    if len(parts) >= 3:
                        await self.broadcast_market(parts[2], data)
                elif channel.startswith("invexia:portfolio:"):
                    try:
                        uid = int(channel.split(":", 2)[2])
                        await self.broadcast_portfolio(uid, data)
                    except ValueError:
                        pass
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("Redis Pub/Sub listener error: %s", exc)
        finally:
            await pubsub.aclose()

    def start_pubsub_listener(self) -> None:
        if self._listener_task is None or self._listener_task.done():
            self._stop_event.clear()
            self._listener_task = asyncio.create_task(self._pubsub_loop())

    async def stop_pubsub_listener(self) -> None:
        self._stop_event.set()
        if self._listener_task is not None:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
            self._listener_task = None


ws_manager = WebSocketManager()

