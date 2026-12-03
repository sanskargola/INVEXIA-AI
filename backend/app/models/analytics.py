from datetime import datetime
from decimal import Decimal
import enum

from sqlalchemy import Boolean, DECIMAL, Enum, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AlertCondition(str, enum.Enum):
    PRICE_ABOVE = "PRICE_ABOVE"
    PRICE_BELOW = "PRICE_BELOW"
    PCT_GAIN_ABOVE = "PCT_GAIN_ABOVE"
    PCT_DROP_BELOW = "PCT_DROP_BELOW"


class ChatRole(str, enum.Enum):
    USER = "USER"
    ASSISTANT = "ASSISTANT"


def _enum_values(enum_cls):
    return [member.value for member in enum_cls]


class PriceAlert(Base):
    __tablename__ = "price_alerts"
    __table_args__ = (
        Index("idx_alerts_user_active", "user_id", "is_active", "triggered"),
        Index("idx_alerts_inst_active", "instrument_id", "is_active", "triggered"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    condition: Mapped[AlertCondition] = mapped_column(
        Enum(AlertCondition, values_callable=_enum_values, name="alert_cond_enum"), nullable=False
    )
    target_value: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    triggered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    triggered_price: Mapped[Decimal | None] = mapped_column(DECIMAL(14, 4), nullable=True)
    triggered_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class AiChatMessage(Base):
    __tablename__ = "ai_chat_messages"
    __table_args__ = (Index("idx_copilot_user_time", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    role: Mapped[ChatRole] = mapped_column(
        Enum(ChatRole, values_callable=_enum_values, name="chat_role_enum"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    context_snapshot_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )
