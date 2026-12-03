from typing import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings, validate_mysql_dsn


class Base(DeclarativeBase):
    """Shared SQLAlchemy 2.0 Declarative Base for all 19 MySQL 8 tables."""


def build_async_engine(database_url: str | None = None) -> AsyncEngine:
    url = validate_mysql_dsn(database_url or get_settings().DATABASE_URL)
    return create_async_engine(
        url,
        echo=False,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=10,
        max_overflow=20,
    )


engine: AsyncEngine = build_async_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def verify_mysql_connection(target_engine: AsyncEngine | None = None) -> str:
    """Fail fast if MySQL 8 is unreachable or rejects SELECT 1."""
    eng = target_engine or engine
    if eng.dialect.name != "mysql":
        raise RuntimeError(
            f"Unsupported database dialect '{eng.dialect.name}'. MySQL 8 is required."
        )
    async with eng.connect() as conn:
        ping = await conn.execute(text("SELECT 1"))
        if ping.scalar() != 1:
            raise RuntimeError("MySQL connectivity probe SELECT 1 failed.")
        ver_res = await conn.execute(text("SELECT VERSION()"))
        version = str(ver_res.scalar() or "")
        if not version.startswith("8."):
            raise RuntimeError(f"Expected MySQL 8.x, got version '{version}'.")
        return version


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session

