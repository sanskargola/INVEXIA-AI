from contextlib import asynccontextmanager
import logging
from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import engine, verify_mysql_connection
from app.core.redis_client import close_redis, verify_redis_connection
from app.providers import get_market_data_provider
from app.routers import (
    alerts,
    algo,
    analytics,
    auth,
    charts,
    copilot,
    health,
    paper,
    predictions,
    stocks,
    technical,
    users,
    ws,
)
from app.ws.manager import ws_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("invexia.backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Strict Fail-Fast Startup Verification
    mysql_version = await verify_mysql_connection()
    await verify_redis_connection()
    logger.info("Connected to MySQL %s and Redis 7 successfully.", mysql_version)

    provider = get_market_data_provider()
    await provider.connect()
    ws_manager.start_pubsub_listener()

    try:
        yield
    finally:
        await ws_manager.stop_pubsub_listener()
        await provider.disconnect()
        await close_redis()
        await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="INVEXIA API",
        version="0.1.0",
        description="Live NSE/BSE AI Trading, Paper Broker & Quantitative Analytics Platform",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(stocks.router)
    app.include_router(charts.router)
    app.include_router(technical.router)
    app.include_router(paper.router)
    app.include_router(predictions.router)
    app.include_router(algo.router)
    app.include_router(analytics.router)
    app.include_router(alerts.router)
    app.include_router(copilot.router)
    app.include_router(ws.router)
    return app


app = create_app()
