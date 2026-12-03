from datetime import date, datetime
from decimal import Decimal
import enum
from typing import Any, Dict, List

from sqlalchemy import (
    Boolean,
    Date,
    DECIMAL,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, INTEGER, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.market import Timeframe


class MlModelType(str, enum.Enum):
    LINEAR_REGRESSION = "LINEAR_REGRESSION"
    RANDOM_FOREST = "RANDOM_FOREST"
    SVM = "SVM"
    XGBOOST = "XGBOOST"
    LSTM = "LSTM"
    GRU = "GRU"
    TRANSFORMER = "TRANSFORMER"


class PredictionSignal(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class AlgoMode(str, enum.Enum):
    SCALPING = "SCALPING"
    INTRADAY = "INTRADAY"


class RequiredTier(str, enum.Enum):
    FREE = "FREE"
    PREMIUM = "PREMIUM"


class DeploymentStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    KILLED = "KILLED"
    SQUARED_OFF = "SQUARED_OFF"


def _enum_values(enum_cls):
    return [member.value for member in enum_cls]


class MlModel(Base):
    __tablename__ = "ml_models"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id", "model_type", "timeframe", "version", name="uq_ml_model_ver"
        ),
        Index("idx_ml_active", "instrument_id", "timeframe", "is_active"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    model_type: Mapped[MlModelType] = mapped_column(
        Enum(MlModelType, values_callable=_enum_values, name="ml_model_type_enum"),
        nullable=False,
    )
    timeframe: Mapped[Timeframe] = mapped_column(
        Enum(Timeframe, values_callable=_enum_values, name="ml_tf_enum"),
        nullable=False,
        default=Timeframe.D1,
    )
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(512), nullable=False)
    scaler_path: Mapped[str] = mapped_column(String(512), nullable=False)
    lookback_window: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=60)
    feature_columns_json: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    hyperparams_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    train_start_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    train_end_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    trained_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class MlEvaluation(Base):
    __tablename__ = "ml_evaluations"
    __table_args__ = (
        Index("idx_eval_inst_model", "instrument_id", "model_id", "evaluated_at"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    model_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    eval_start_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    eval_end_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    sample_count: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    mae: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    rmse: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    mape: Mapped[Decimal] = mapped_column(DECIMAL(10, 4), nullable=False)
    directional_accuracy: Mapped[Decimal] = mapped_column(DECIMAL(7, 4), nullable=False)
    residual_std: Mapped[Decimal] = mapped_column(DECIMAL(14, 6), nullable=False)
    ensemble_weight: Mapped[Decimal] = mapped_column(
        DECIMAL(8, 6), nullable=False, default=Decimal("0.000000")
    )
    evaluated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class MlPrediction(Base):
    __tablename__ = "ml_predictions"
    __table_args__ = (
        Index("idx_pred_inst_time", "instrument_id", "timeframe", "predicted_at"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    model_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("ml_models.id", ondelete="SET NULL"), nullable=True
    )
    is_ensemble: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    timeframe: Mapped[Timeframe] = mapped_column(
        Enum(Timeframe, values_callable=_enum_values, name="pred_tf_enum"),
        nullable=False,
        default=Timeframe.D1,
    )
    reference_close: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    predicted_log_return: Mapped[Decimal] = mapped_column(DECIMAL(12, 8), nullable=False)
    predicted_price: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    expected_pct_change: Mapped[Decimal] = mapped_column(DECIMAL(10, 4), nullable=False)
    ci_lower_price: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    ci_upper_price: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    signal: Mapped[PredictionSignal] = mapped_column(
        Enum(PredictionSignal, values_callable=_enum_values, name="pred_signal_enum"),
        nullable=False,
        default=PredictionSignal.HOLD,
    )
    confidence_score: Mapped[Decimal] = mapped_column(DECIMAL(7, 4), nullable=False)
    target_timestamp: Mapped[datetime] = mapped_column(DATETIME(fsp=6), nullable=False)
    predicted_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class AlgoStrategy(Base):
    __tablename__ = "algo_strategies"
    __table_args__ = (UniqueConstraint("code", name="uq_strategy_code"),)

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    mode: Mapped[AlgoMode] = mapped_column(
        Enum(AlgoMode, values_callable=_enum_values, name="algo_mode_enum"), nullable=False
    )
    required_tier: Mapped[RequiredTier] = mapped_column(
        Enum(RequiredTier, values_callable=_enum_values, name="required_tier_enum"),
        nullable=False,
        default=RequiredTier.PREMIUM,
    )
    strategy_class: Mapped[str] = mapped_column(String(64), nullable=False)
    default_params_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )


class AlgoDeployment(Base):
    __tablename__ = "algo_deployments"
    __table_args__ = (
        Index("idx_deploy_status", "status", "instrument_id"),
        Index("idx_deploy_user", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    strategy_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("algo_strategies.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    mode: Mapped[AlgoMode] = mapped_column(
        Enum(AlgoMode, values_callable=_enum_values, name="deploy_mode_enum"), nullable=False
    )
    timeframe: Mapped[Timeframe] = mapped_column(
        Enum(Timeframe, values_callable=_enum_values, name="deploy_tf_enum"),
        nullable=False,
        default=Timeframe.M5,
    )
    params_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    max_position_qty: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    max_daily_loss_inr: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    daily_realized_pnl: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    status: Mapped[DeploymentStatus] = mapped_column(
        Enum(DeploymentStatus, values_callable=_enum_values, name="deploy_status_enum"),
        nullable=False,
        default=DeploymentStatus.PAUSED,
    )
    last_signal_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"),
    )


class BacktestRun(Base):
    __tablename__ = "backtest_runs"
    __table_args__ = (Index("idx_backtest_user_time", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    strategy_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("algo_strategies.id", ondelete="RESTRICT"), nullable=False
    )
    instrument_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    timeframe: Mapped[Timeframe] = mapped_column(
        Enum(Timeframe, values_callable=_enum_values, name="backtest_tf_enum"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    initial_capital: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    final_capital: Mapped[Decimal] = mapped_column(DECIMAL(14, 4), nullable=False)
    params_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    total_trades: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    winning_trades: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    losing_trades: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, default=0)
    win_rate: Mapped[Decimal] = mapped_column(
        DECIMAL(7, 4), nullable=False, default=Decimal("0.0000")
    )
    total_pnl: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    max_drawdown_pct: Mapped[Decimal] = mapped_column(
        DECIMAL(8, 4), nullable=False, default=Decimal("0.0000")
    )
    max_drawdown_inr: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    avg_profit: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    avg_loss: Mapped[Decimal] = mapped_column(
        DECIMAL(14, 4), nullable=False, default=Decimal("0.0000")
    )
    profit_factor: Mapped[Decimal] = mapped_column(
        DECIMAL(10, 4), nullable=False, default=Decimal("0.0000")
    )
    sharpe_ratio: Mapped[Decimal] = mapped_column(
        DECIMAL(10, 4), nullable=False, default=Decimal("0.0000")
    )
    equity_curve_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False)
    trades_log_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("CURRENT_TIMESTAMP(6)")
    )

