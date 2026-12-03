import asyncio
from pathlib import Path
import sys
from typing import AsyncGenerator

from alembic import command
from alembic.config import Config
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings, validate_mysql_dsn  # noqa: E402
from app.core.database import build_async_engine  # noqa: E402
from app.core.redis_client import close_redis  # noqa: E402


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_database_url() -> str:
    settings = get_settings()
    url = settings.TEST_DATABASE_URL or settings.DATABASE_URL
    return validate_mysql_dsn(url, "TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def apply_test_migrations(test_database_url: str) -> None:
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", test_database_url)
    command.upgrade(alembic_cfg, "head")


@pytest_asyncio.fixture
async def db_session(
    apply_test_migrations: None, test_database_url: str
) -> AsyncGenerator[AsyncSession, None]:
    eng = build_async_engine(test_database_url)
    session_factory = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await eng.dispose()
    await close_redis()
