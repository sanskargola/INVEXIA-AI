from datetime import datetime
from decimal import Decimal
import enum

from sqlalchemy import (
    Boolean,
    DECIMAL,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ExchangeType(str, enum.Enum):
    NSE = "NSE"
    BSE = "BSE"
    INDEX = "INDEX"


class InstrumentType(str, enum.Enum):
    EQUITY = "EQUITY"
    INDEX = "INDEX"
    ETF = "ETF"


class Timeframe(str, enum.Enum):
    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    H1 = "1h"
    D1 = "1d"


class SummarySignal(str, enum.Enum):
    STRONG_BUY = "STRONG_BUY"
    BUY = "BUY"
    NEUTRAL = "NEUTRAL"
    SELL = "SELL"
    STRONG_SELL = "STRONG_SELL"


def _enum_values(enum_cls):
    return [member.value for member in enum_cls]


class Instrument(Base):
    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("provider_symbol", name="uq_inst_provider_sym"),
        UniqueConstraint("symbol", "exchange", name="uq_inst_sym_ex"),
        Index("idx_inst_company", "company_name"),
        Index("idx_inst_isin", "isin"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[ExchangeType] = mapped_column(
        Enum(ExchangeType, values_callable=_enum_values, name="exchange_type_enum"),
        nullable=False,
        default=ExchangeType.NSE,
    )
    provider_symbol: Mapped[str] = mapped_column(String(40), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    isin: Mapped[str | None] = mapped_column(String(16), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    instrument_type: Mapped[InstrumentType] = mapped_column(
        Enum(InstrumentType, values_callable=_enum_values, name="instrument_type_enum"),
        nullable=False,
        default=InstrumentType.EQUITY,
    )
    lot_size: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=1)
    tick_size: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0500")
    )
    last_price: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    prev_close: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    last_volume: Mapped[int | None] = mapped_column(BIGINT(unsigned=True), nullable=True)
    last_tick_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"),
    )


class OhlcvCandle(Base):
    __tablename__ = "ohlcv_candles"
    __table_args__ = (
        UniqueConstraint("instrument_id", "timeframe", "timestamp", name="uq_candle_inst_tf_ts"),
        Index("idx_candle_tf_ts", "timeframe", "timestamp"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    timeframe: Mapped[Timeframe] = mapped_column(
        Enum(Timeframe, values_callable=_enum_values, name="candle_tf_enum"), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    open: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    high: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    low: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    close: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    adj_close: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    adj_factor: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 6), nullable=False, default=Decimal("1.000000")
    )
    volume: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False, default=0)
    source_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="yfinance")


class Watchlist(Base):
    __tablename__ = "watchlists"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "list_name", "instrument_id", name="uq_watchlist_user_list_inst"
        ),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    list_name: Mapped[str] = mapped_column(String(64), nullable=False, default="Default")
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class TechnicalSignal(Base):
    __tablename__ = "technical_signals"
    __table_args__ = (
        UniqueConstraint("instrument_id", "timeframe", "computed_at", name="uq_tech_inst_tf_ts"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    timeframe: Mapped[Timeframe] = mapped_column(
        Enum(Timeframe, values_callable=_enum_values, name="tech_tf_enum"), nullable=False
    )
    computed_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    rsi_14: Mapped[Decimal | None] = mapped_column(DECIMAL(10, 4), nullable=True)
    macd: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    macd_signal: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    macd_hist: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    sma_20: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    sma_50: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    ema_12: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    ema_26: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    bb_upper: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    bb_middle: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    bb_lower: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    atr_14: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    vwap: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    stoch_rsi_k: Mapped[Decimal | None] = mapped_column(DECIMAL(10, 4), nullable=True)
    stoch_rsi_d: Mapped[Decimal | None] = mapped_column(DECIMAL(10, 4), nullable=True)
    summary_signal: Mapped[SummarySignal] = mapped_column(
        Enum(SummarySignal, values_callable=_enum_values, name="summary_signal_enum"),
        nullable=False,
        default=SummarySignal.NEUTRAL,
    )

