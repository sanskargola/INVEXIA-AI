"""Initial INVEXIA 19-table MySQL 8 schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-01 00:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("role", sa.Enum("USER", "ADMIN", name="user_role_enum"), nullable=False, server_default="USER"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # 2. refresh_tokens
    op.create_table(
        "refresh_tokens",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("token_hash", sa.CHAR(64), nullable=False),
        sa.Column("expires_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("revoked_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_token_hash"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_refresh_user_exp", "refresh_tokens", ["user_id", "expires_at"])

    # 3. subscription_plans
    op.create_table(
        "subscription_plans",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("price_inr", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("billing_cycle_days", mysql.INTEGER(unsigned=True), nullable=False, server_default="30"),
        sa.Column("features_json", mysql.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_plan_code"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # 4. subscriptions
    op.create_table(
        "subscriptions",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("plan_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("status", sa.Enum("ACTIVE", "EXPIRED", "CANCELLED", name="sub_status_enum"), nullable=False, server_default="ACTIVE"),
        sa.Column("starts_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("ends_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("activation_ref", sa.String(64), nullable=False),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["plan_id"], ["subscription_plans.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("activation_ref", name="uq_sub_activation_ref"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_subs_user_status", "subscriptions", ["user_id", "status", "ends_at"])

    # 5. instruments
    op.create_table(
        "instruments",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("symbol", sa.String(32), nullable=False),
        sa.Column("exchange", sa.Enum("NSE", "BSE", "INDEX", name="exchange_type_enum"), nullable=False, server_default="NSE"),
        sa.Column("provider_symbol", sa.String(40), nullable=False),
        sa.Column("company_name", sa.String(200), nullable=False),
        sa.Column("isin", sa.String(16), nullable=True),
        sa.Column("sector", sa.String(100), nullable=True),
        sa.Column("instrument_type", sa.Enum("EQUITY", "INDEX", "ETF", name="instrument_type_enum"), nullable=False, server_default="EQUITY"),
        sa.Column("lot_size", mysql.INTEGER(unsigned=True), nullable=False, server_default="1"),
        sa.Column("tick_size", sa.DECIMAL(14, 4), nullable=False, server_default="0.0500"),
        sa.Column("last_price", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("prev_close", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("last_volume", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column("last_tick_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_symbol", name="uq_inst_provider_sym"),
        sa.UniqueConstraint("symbol", "exchange", name="uq_inst_sym_ex"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_inst_company", "instruments", ["company_name"])
    op.create_index("idx_inst_isin", "instruments", ["isin"])

    # 6. ohlcv_candles
    op.create_table(
        "ohlcv_candles",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("timeframe", sa.Enum("1m", "5m", "15m", "1h", "1d", name="candle_tf_enum"), nullable=False),
        sa.Column("timestamp", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("open", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("high", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("low", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("close", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("adj_close", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("adj_factor", sa.DECIMAL(14, 6), nullable=False, server_default="1.000000"),
        sa.Column("volume", mysql.BIGINT(unsigned=True), nullable=False, server_default="0"),
        sa.Column("source_provider", sa.String(32), nullable=False, server_default="yfinance"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instrument_id", "timeframe", "timestamp", name="uq_candle_inst_tf_ts"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_candle_tf_ts", "ohlcv_candles", ["timeframe", "timestamp"])

    # 7. watchlists
    op.create_table(
        "watchlists",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("list_name", sa.String(64), nullable=False, server_default="Default"),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "list_name", "instrument_id", name="uq_watchlist_user_list_inst"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # 8. technical_signals
    op.create_table(
        "technical_signals",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("timeframe", sa.Enum("1m", "5m", "15m", "1h", "1d", name="tech_tf_enum"), nullable=False),
        sa.Column("computed_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("rsi_14", sa.DECIMAL(10, 4), nullable=True),
        sa.Column("macd", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("macd_signal", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("macd_hist", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("sma_20", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("sma_50", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("ema_12", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("ema_26", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("bb_upper", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("bb_middle", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("bb_lower", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("atr_14", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("vwap", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("stoch_rsi_k", sa.DECIMAL(10, 4), nullable=True),
        sa.Column("stoch_rsi_d", sa.DECIMAL(10, 4), nullable=True),
        sa.Column("summary_signal", sa.Enum("STRONG_BUY", "BUY", "NEUTRAL", "SELL", "STRONG_SELL", name="summary_signal_enum"), nullable=False, server_default="NEUTRAL"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instrument_id", "timeframe", "computed_at", name="uq_tech_inst_tf_ts"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # 9. virtual_accounts
    op.create_table(
        "virtual_accounts",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False, server_default="INR"),
        sa.Column("cash_balance", sa.DECIMAL(14, 4), nullable=False, server_default="100000.0000"),
        sa.Column("reserved_balance", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("realized_pnl", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.CheckConstraint("cash_balance >= 0 AND reserved_balance >= 0", name="ck_vacc_non_negative"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_vacc_user"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # 10. virtual_ledger
    op.create_table(
        "virtual_ledger",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("account_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("entry_type", sa.Enum("INITIAL_GRANT", "DEPOSIT", "WITHDRAWAL", "ORDER_HOLD", "ORDER_RELEASE", "TRADE_DEBIT", "TRADE_CREDIT", "FEE_DEBIT", name="ledger_entry_type_enum"), nullable=False),
        sa.Column("amount", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("cash_balance_before", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("cash_balance_after", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("reserved_balance_before", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("reserved_balance_after", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("reference_type", sa.String(32), nullable=False),
        sa.Column("reference_id", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(96), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["account_id"], ["virtual_accounts.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_ledger_idempotency"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_ledger_acc_created", "virtual_ledger", ["account_id", "created_at"])

    # 11. algo_strategies
    op.create_table(
        "algo_strategies",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("mode", sa.Enum("SCALPING", "INTRADAY", name="algo_mode_enum"), nullable=False),
        sa.Column("required_tier", sa.Enum("FREE", "PREMIUM", name="required_tier_enum"), nullable=False, server_default="PREMIUM"),
        sa.Column("strategy_class", sa.String(64), nullable=False),
        sa.Column("default_params_json", mysql.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_strategy_code"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # 12. algo_deployments (must precede orders due to FK)
    op.create_table(
        "algo_deployments",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("strategy_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("mode", sa.Enum("SCALPING", "INTRADAY", name="deploy_mode_enum"), nullable=False),
        sa.Column("timeframe", sa.Enum("1m", "5m", "15m", name="deploy_tf_enum"), nullable=False, server_default="5m"),
        sa.Column("params_json", mysql.JSON(), nullable=False),
        sa.Column("max_position_qty", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("max_daily_loss_inr", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("daily_realized_pnl", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("status", sa.Enum("ACTIVE", "PAUSED", "STOPPED", "KILLED", "SQUARED_OFF", name="deploy_status_enum"), nullable=False, server_default="PAUSED"),
        sa.Column("last_signal_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("last_error", sa.String(255), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["strategy_id"], ["algo_strategies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_deploy_status", "algo_deployments", ["status", "instrument_id"])
    op.create_index("idx_deploy_user", "algo_deployments", ["user_id", "status"])

    # 13. orders
    op.create_table(
        "orders",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("account_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("algo_deployment_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column("side", sa.Enum("BUY", "SELL", name="order_side_enum"), nullable=False),
        sa.Column("order_type", sa.Enum("MARKET", "LIMIT", "SL", "SL_M", name="order_type_enum"), nullable=False),
        sa.Column("product_type", sa.Enum("CNC", "MIS", name="product_type_enum"), nullable=False, server_default="CNC"),
        sa.Column("quantity", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("filled_quantity", mysql.INTEGER(unsigned=True), nullable=False, server_default="0"),
        sa.Column("limit_price", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("trigger_price", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("avg_fill_price", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("reserved_amount", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("status", sa.Enum("PENDING", "OPEN", "PARTIALLY_FILLED", "FILLED", "CANCELLED", "REJECTED", name="order_status_enum"), nullable=False, server_default="PENDING"),
        sa.Column("idempotency_key", sa.String(96), nullable=False),
        sa.Column("rejection_reason", sa.String(255), nullable=True),
        sa.Column("placed_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.CheckConstraint("quantity > 0 AND filled_quantity <= quantity", name="ck_orders_qty_valid"),
        sa.ForeignKeyConstraint(["account_id"], ["virtual_accounts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["algo_deployment_id"], ["algo_deployments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_orders_idempotency"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_orders_open_inst", "orders", ["status", "instrument_id"])
    op.create_index("idx_orders_user_status", "orders", ["user_id", "status", "placed_at"])

    # 14. trades
    op.create_table(
        "trades",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("order_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("side", sa.Enum("BUY", "SELL", name="trade_side_enum"), nullable=False),
        sa.Column("quantity", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("execution_price", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("slippage_amount", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("fees_amount", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("net_amount", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("realized_pnl", sa.DECIMAL(14, 4), nullable=True),
        sa.Column("executed_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_trades_order", "trades", ["order_id"])
    op.create_index("idx_trades_user_time", "trades", ["user_id", "executed_at"])

    # 15. positions
    op.create_table(
        "positions",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("account_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("product_type", sa.Enum("CNC", "MIS", name="pos_product_type_enum"), nullable=False, server_default="CNC"),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reserved_sell_qty", mysql.INTEGER(unsigned=True), nullable=False, server_default="0"),
        sa.Column("avg_entry_price", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("realized_pnl", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("updated_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["account_id"], ["virtual_accounts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "instrument_id", "product_type", name="uq_pos_user_inst_prod"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )

    # 16. ml_models
    op.create_table(
        "ml_models",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("model_type", sa.Enum("LINEAR_REGRESSION", "RANDOM_FOREST", "XGBOOST", "LSTM", "GRU", "TRANSFORMER", name="ml_model_type_enum"), nullable=False),
        sa.Column("timeframe", sa.Enum("1m", "5m", "15m", "1h", "1d", name="ml_tf_enum"), nullable=False, server_default="1d"),
        sa.Column("version", sa.String(40), nullable=False),
        sa.Column("artifact_path", sa.String(512), nullable=False),
        sa.Column("scaler_path", sa.String(512), nullable=False),
        sa.Column("lookback_window", mysql.INTEGER(unsigned=True), nullable=False, server_default="60"),
        sa.Column("feature_columns_json", mysql.JSON(), nullable=False),
        sa.Column("hyperparams_json", mysql.JSON(), nullable=False),
        sa.Column("train_start_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("train_end_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("trained_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instrument_id", "model_type", "timeframe", "version", name="uq_ml_model_ver"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_ml_active", "ml_models", ["instrument_id", "timeframe", "is_active"])

    # 17. ml_evaluations
    op.create_table(
        "ml_evaluations",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("model_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("eval_start_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("eval_end_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("sample_count", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("mae", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("rmse", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("mape", sa.DECIMAL(10, 4), nullable=False),
        sa.Column("directional_accuracy", sa.DECIMAL(7, 4), nullable=False),
        sa.Column("residual_std", sa.DECIMAL(14, 6), nullable=False),
        sa.Column("ensemble_weight", sa.DECIMAL(8, 6), nullable=False, server_default="0.000000"),
        sa.Column("evaluated_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_id"], ["ml_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_eval_inst_model", "ml_evaluations", ["instrument_id", "model_id", "evaluated_at"])

    # 18. ml_predictions
    op.create_table(
        "ml_predictions",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("model_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column("is_ensemble", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("timeframe", sa.Enum("1m", "5m", "15m", "1h", "1d", name="pred_tf_enum"), nullable=False, server_default="1d"),
        sa.Column("reference_close", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("predicted_log_return", sa.DECIMAL(12, 8), nullable=False),
        sa.Column("predicted_price", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("expected_pct_change", sa.DECIMAL(10, 4), nullable=False),
        sa.Column("ci_lower_price", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("ci_upper_price", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("signal", sa.Enum("BUY", "SELL", "HOLD", name="pred_signal_enum"), nullable=False, server_default="HOLD"),
        sa.Column("confidence_score", sa.DECIMAL(7, 4), nullable=False),
        sa.Column("target_timestamp", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("predicted_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_id"], ["ml_models.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_pred_inst_time", "ml_predictions", ["instrument_id", "timeframe", "predicted_at"])

    # 19. backtest_runs
    op.create_table(
        "backtest_runs",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("user_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("strategy_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("instrument_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("timeframe", sa.Enum("1m", "5m", "15m", "1h", "1d", name="backtest_tf_enum"), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("initial_capital", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("final_capital", sa.DECIMAL(14, 4), nullable=False),
        sa.Column("params_json", mysql.JSON(), nullable=False),
        sa.Column("total_trades", mysql.INTEGER(unsigned=True), nullable=False, server_default="0"),
        sa.Column("winning_trades", mysql.INTEGER(unsigned=True), nullable=False, server_default="0"),
        sa.Column("losing_trades", mysql.INTEGER(unsigned=True), nullable=False, server_default="0"),
        sa.Column("win_rate", sa.DECIMAL(7, 4), nullable=False, server_default="0.0000"),
        sa.Column("total_pnl", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("max_drawdown_pct", sa.DECIMAL(8, 4), nullable=False, server_default="0.0000"),
        sa.Column("max_drawdown_inr", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("avg_profit", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("avg_loss", sa.DECIMAL(14, 4), nullable=False, server_default="0.0000"),
        sa.Column("profit_factor", sa.DECIMAL(10, 4), nullable=False, server_default="0.0000"),
        sa.Column("sharpe_ratio", sa.DECIMAL(10, 4), nullable=False, server_default="0.0000"),
        sa.Column("equity_curve_json", mysql.JSON(), nullable=False),
        sa.Column("trades_log_json", mysql.JSON(), nullable=False),
        sa.Column("created_at", mysql.DATETIME(fsp=6), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP(6)")),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["strategy_id"], ["algo_strategies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index("idx_backtest_user_time", "backtest_runs", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("backtest_runs")
    op.drop_table("ml_predictions")
    op.drop_table("ml_evaluations")
    op.drop_table("ml_models")
    op.drop_table("positions")
    op.drop_table("trades")
    op.drop_table("orders")
    op.drop_table("algo_deployments")
    op.drop_table("algo_strategies")
    op.drop_table("virtual_ledger")
    op.drop_table("virtual_accounts")
    op.drop_table("technical_signals")
    op.drop_table("watchlists")
    op.drop_table("ohlcv_candles")
    op.drop_table("instruments")
    op.drop_table("subscriptions")
    op.drop_table("subscription_plans")
    op.drop_table("refresh_tokens")
    op.drop_table("users")

