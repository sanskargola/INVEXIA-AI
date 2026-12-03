"""Seed subscription plans and built-in algo strategy catalog metadata (zero market data).

Revision ID: 0002_seed_catalog
Revises: 0001_initial_schema
Create Date: 2026-12-01 00:01:00
"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_seed_catalog"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    plans = [
        (
            "FREE",
            "Free Explorer",
            "0.0000",
            3650,
            json.dumps(
                {
                    "stock_search": True,
                    "interactive_charts": True,
                    "basic_indicators": True,
                    "paper_trading": True,
                    "ml_baseline_only": True,
                    "ml_all_models": False,
                    "ensemble": False,
                    "algo_scalper": False,
                    "algo_intraday": False,
                    "advanced_backtest": False,
                    "ai_copilot": False,
                }
            ),
        ),
        (
            "PREMIUM_MONTHLY",
            "Pro Quant Monthly",
            "999.0000",
            30,
            json.dumps(
                {
                    "stock_search": True,
                    "interactive_charts": True,
                    "basic_indicators": True,
                    "paper_trading": True,
                    "ml_baseline_only": True,
                    "ml_all_models": True,
                    "ensemble": True,
                    "algo_scalper": True,
                    "algo_intraday": True,
                    "advanced_backtest": True,
                    "ai_copilot": True,
                }
            ),
        ),
        (
            "PREMIUM_ANNUAL",
            "Pro Quant Annual",
            "9999.0000",
            365,
            json.dumps(
                {
                    "stock_search": True,
                    "interactive_charts": True,
                    "basic_indicators": True,
                    "paper_trading": True,
                    "ml_baseline_only": True,
                    "ml_all_models": True,
                    "ensemble": True,
                    "algo_scalper": True,
                    "algo_intraday": True,
                    "advanced_backtest": True,
                    "ai_copilot": True,
                }
            ),
        ),
    ]

    for code, name, price_inr, cycle_days, features in plans:
        conn.execute(
            sa.text(
                """
                INSERT INTO subscription_plans (code, name, price_inr, billing_cycle_days, features_json, is_active)
                VALUES (:code, :name, :price_inr, :cycle_days, :features, 1)
                """
            ),
            {
                "code": code,
                "name": name,
                "price_inr": price_inr,
                "cycle_days": cycle_days,
                "features": features,
            },
        )

    strategies = [
        (
            "RSI_MEAN_REVERSION",
            "RSI Mean Reversion (Baseline)",
            "INTRADAY",
            "FREE",
            "RsiMeanReversionStrategy",
            json.dumps({"rsi_period": 14, "oversold": 30, "overbought": 70, "quantity": 10}),
            "Buys when 14-period RSI crosses below oversold threshold and exits on overbought reversal.",
        ),
        (
            "MACD_VWAP_INTRADAY",
            "Intraday Momentum Pack (MACD + VWAP)",
            "INTRADAY",
            "PREMIUM",
            "MacdVwapMomentumStrategy",
            json.dumps(
                {
                    "rsi_min": 45,
                    "rsi_max": 72,
                    "volume_multiplier": 1.2,
                    "stop_loss_pct": 1.0,
                    "target_pct": 2.0,
                    "quantity": 15,
                }
            ),
            "Intraday momentum strategy combining MACD histogram crossover, VWAP trend filter, and 15:15 IST square-off.",
        ),
        (
            "SCALPER_BRACKET",
            "High-Frequency Scalper Pack",
            "SCALPING",
            "PREMIUM",
            "ScalperBracketStrategy",
            json.dumps(
                {
                    "ema_fast": 5,
                    "ema_slow": 13,
                    "target_bps": 35,
                    "stop_loss_bps": 20,
                    "quantity": 25,
                }
            ),
            "Tick-driven scalping engine with strict entry trigger, target profit bracket, and stop-loss protection.",
        ),
        (
            "ML_ENSEMBLE_TREND",
            "6-Model AI Ensemble Signal Strategy",
            "INTRADAY",
            "PREMIUM",
            "MlEnsembleSignalStrategy",
            json.dumps({"min_confidence": 0.55, "min_expected_pct": 0.4, "quantity": 10}),
            "Executes positions aligned with INVEXIA 6-model weighted ensemble predictions.",
        ),
    ]

    for code, name, mode, tier, cls_name, params, desc in strategies:
        conn.execute(
            sa.text(
                """
                INSERT INTO algo_strategies
                    (user_id, code, name, mode, required_tier, strategy_class, default_params_json, description)
                VALUES
                    (NULL, :code, :name, :mode, :tier, :cls_name, :params, :desc)
                """
            ),
            {
                "code": code,
                "name": name,
                "mode": mode,
                "tier": tier,
                "cls_name": cls_name,
                "params": params,
                "desc": desc,
            },
        )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "DELETE FROM algo_strategies WHERE code IN ('RSI_MEAN_REVERSION','MACD_VWAP_INTRADAY','SCALPER_BRACKET','ML_ENSEMBLE_TREND')"
        )
    )
    conn.execute(
        sa.text(
            "DELETE FROM subscription_plans WHERE code IN ('FREE','PREMIUM_MONTHLY','PREMIUM_ANNUAL')"
        )
    )

