import asyncio
import logging

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.market_hours import MarketStatus, get_market_session_status
from app.services.ml_forecast_service import train_symbol
from app.services.paper_broker_service import match_open_limit_orders
from app.services.strategy_engine import step_active_deployments

logger = logging.getLogger("invexia.worker.execution")


async def run_execution_and_retrain_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    last_retrain_date: str | None = None

    while not stop_event.is_set():
        try:
            async with AsyncSessionLocal() as db:
                filled = await match_open_limit_orders(db)
                if filled:
                    logger.info("Matched and filled %d open paper limit order(s).", filled)
        except Exception as exc:
            logger.warning("Limit order matching loop error: %s", exc)

        try:
            async with AsyncSessionLocal() as db:
                algo_actions = await step_active_deployments(db)
                if algo_actions:
                    logger.info("Executed %d live algo deployment action(s).", algo_actions)
        except Exception as exc:
            logger.warning("Algo execution loop error: %s", exc)

        # Scheduled post-market baseline retraining after 15:45 IST
        session = get_market_session_status()
        ist_now = session.ist_time
        today_str = ist_now.strftime("%Y-%m-%d")
        if (
            session.is_trading_day
            and (ist_now.hour > 15 or (ist_now.hour == 15 and ist_now.minute >= 45))
            and last_retrain_date != today_str
        ):
            for sym in settings.default_symbols_list[:3]:
                if stop_event.is_set():
                    break
                try:
                    async with AsyncSessionLocal() as db:
                        await train_symbol(db, sym, "linear_regression", "NSE", "PREMIUM_ANNUAL")
                    logger.info("Post-market ML retraining completed for %s.", sym)
                except Exception as exc:
                    logger.warning("Scheduled retrain skipped for %s: %s", sym, exc)
            last_retrain_date = today_str

        sleep_secs = (
            max(5, settings.MARKET_POLL_INTERVAL_SECONDS)
            if session.status in {MarketStatus.PRE_OPEN, MarketStatus.LIVE}
            else 30
        )
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=sleep_secs)
        except asyncio.TimeoutError:
            continue
