import asyncio
import logging
from pathlib import Path
import signal
import sys

# Ensure backend/app is importable when running `python -m workers.runner` from repo root
_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.database import engine, verify_mysql_connection  # noqa: E402
from app.core.redis_client import close_redis, verify_redis_connection  # noqa: E402
from app.providers import get_market_data_provider  # noqa: E402
from workers.candle_aggregator import run_candle_aggregator_loop  # noqa: E402
from workers.market_ingestion import run_ingestion_loop  # noqa: E402
from workers.trading_executor import run_execution_and_retrain_loop  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("invexia.workers")


async def main() -> None:
    mysql_version = await verify_mysql_connection()
    await verify_redis_connection()
    logger.info("INVEXIA worker booted with MySQL %s and Redis 7.", mysql_version)

    provider = get_market_data_provider()
    await provider.connect()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                loop.add_signal_handler(sig, stop_event.set)
            except NotImplementedError:
                pass

    try:
        await asyncio.gather(
            run_ingestion_loop(stop_event),
            run_candle_aggregator_loop(stop_event),
            run_execution_and_retrain_loop(stop_event),
        )
    finally:
        await provider.disconnect()
        await close_redis()
        await engine.dispose()
        logger.info("INVEXIA worker stopped cleanly.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

