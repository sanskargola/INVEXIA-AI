"""Add price_alerts, ai_chat_messages, and SVM model enum support.

Revision ID: 0003_alerts_copilot_and_svm
Revises: 0002_seed_catalog
Create Date: 2026-12-03 11:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision: str = "0003_alerts_copilot_and_svm"
down_revision: Union[str, None] = "0002_seed_catalog"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE ml_models MODIFY COLUMN model_type "
        "ENUM('LINEAR_REGRESSION','RANDOM_FOREST','SVM','XGBOOST','LSTM','GRU','TRANSFORMER') NOT NULL"
    )

    op.create_table(
        "price_alerts",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column(
            "condition",
            sa.Enum("PRICE_ABOVE", "PRICE_BELOW", "PCT_GAIN_ABOVE", "PCT_DROP_BELOW", name="alert_cond_enum"),
            nullable=False,
        ),
        sa.Column("target_value", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("note", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("triggered", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("triggered_price", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("triggered_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_alerts_user_active", "price_alerts", ["user_id", "is_active", "triggered"])
    op.create_index("idx_alerts_inst_active", "price_alerts", ["instrument_id", "is_active", "triggered"])

    op.create_table(
        "ai_chat_messages",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("symbol", sa.String(32), nullable=True),
        sa.Column("role", sa.Enum("USER", "ASSISTANT", name="chat_role_enum"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("context_snapshot_json", sa.Text(), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_copilot_user_time", "ai_chat_messages", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("ai_chat_messages")
    op.drop_table("price_alerts")
    op.execute(
        "ALTER TABLE ml_models MODIFY COLUMN model_type "
        "ENUM('LINEAR_REGRESSION','RANDOM_FOREST','XGBOOST','LSTM','GRU','TRANSFORMER') NOT NULL"
    )
