from datetime import datetime
from decimal import Decimal
import enum

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DECIMAL,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LedgerEntryType(str, enum.Enum):
    INITIAL_GRANT = "INITIAL_GRANT"
    DEPOSIT = "DEPOSIT"
    WITHDRAWAL = "WITHDRAWAL"
    ORDER_HOLD = "ORDER_HOLD"
    ORDER_RELEASE = "ORDER_RELEASE"
    TRADE_DEBIT = "TRADE_DEBIT"
    TRADE_CREDIT = "TRADE_CREDIT"
    FEE_DEBIT = "FEE_DEBIT"


class OrderSide(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, enum.Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    SL = "SL"
    SL_M = "SL_M"


class ProductType(str, enum.Enum):
    CNC = "CNC"
    MIS = "MIS"


class OrderStatus(str, enum.Enum):
    PENDING = "PENDING"
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


def _enum_values(enum_cls):
    return [member.value for member in enum_cls]


class VirtualAccount(Base):
    __tablename__ = "virtual_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_vacc_user"),
        CheckConstraint(
            "cash_balance >= 0 AND reserved_balance >= 0",
            name="ck_vacc_non_negative",
        ),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR")
    cash_balance: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("100000.0000")
    )
    reserved_balance: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    realized_pnl: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"),
    )


class VirtualLedger(Base):
    __tablename__ = "virtual_ledger"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_ledger_idempotency"),
        Index("idx_ledger_acc_created", "account_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("virtual_accounts.id", ondelete="RESTRICT"),
        nullable=False,
    )
    entry_type: Mapped[LedgerEntryType] = mapped_column(
        Enum(LedgerEntryType, values_callable=_enum_values, name="ledger_entry_type_enum"),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    cash_balance_before: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    cash_balance_after: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    reserved_balance_before: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    reserved_balance_after: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    reference_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reference_id: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(96), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_orders_idempotency"),
        Index("idx_orders_user_status", "user_id", "status", "placed_at"),
        Index("idx_orders_open_inst", "status", "instrument_id"),
        CheckConstraint(
            "quantity > 0 AND filled_quantity <= quantity",
            name="ck_orders_qty_valid",
        ),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("virtual_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    algo_deployment_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("algo_deployments.id", ondelete="SET NULL"),
        nullable=True,
    )
    side: Mapped[OrderSide] = mapped_column(
        Enum(OrderSide, values_callable=_enum_values, name="order_side_enum"), nullable=False
    )
    order_type: Mapped[OrderType] = mapped_column(
        Enum(OrderType, values_callable=_enum_values, name="order_type_enum"), nullable=False
    )
    product_type: Mapped[ProductType] = mapped_column(
        Enum(ProductType, values_callable=_enum_values, name="product_type_enum"),
        nullable=False,
        default=ProductType.CNC,
    )
    quantity: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    filled_quantity: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    limit_price: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    trigger_price: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    avg_fill_price: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    reserved_amount: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, values_callable=_enum_values, name="order_status_enum"),
        nullable=False,
        default=OrderStatus.PENDING,
    )
    idempotency_key: Mapped[str] = mapped_column(String(96), nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    placed_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"),
    )


class Trade(Base):
    __tablename__ = "trades"
    __table_args__ = (
        Index("idx_trades_user_time", "user_id", "executed_at"),
        Index("idx_trades_order", "order_id"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    side: Mapped[OrderSide] = mapped_column(
        Enum(OrderSide, values_callable=_enum_values, name="trade_side_enum"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    execution_price: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    slippage_amount: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    fees_amount: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    net_amount: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    realized_pnl: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "instrument_id", "product_type", name="uq_pos_user_inst_prod"
        ),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("virtual_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    product_type: Mapped[ProductType] = mapped_column(
        Enum(ProductType, values_callable=_enum_values, name="pos_product_type_enum"),
        nullable=False,
        default=ProductType.CNC,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_sell_qty: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    avg_entry_price: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    realized_pnl: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"),
    )

