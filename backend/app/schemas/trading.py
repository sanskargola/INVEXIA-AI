from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List

from pydantic import BaseModel, Field


class PlaceOrderRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE|INDEX)$")
    side: str = Field(..., pattern="^(BUY|SELL)$")
    order_type: str = Field(default="MARKET", pattern="^(MARKET|LIMIT)$")
    product_type: str = Field(default="CNC", pattern="^(CNC|MIS)$")
    quantity: int = Field(..., gt=0, le=100000)
    limit_price: Decimal | None = Field(default=None, gt=0)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=96)


class CashTransferRequest(BaseModel):
    amount: Decimal = Field(..., gt=0, le=Decimal("10000000.0000"))
    note: str | None = Field(default=None, max_length=120)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=96)


class OrderOut(BaseModel):
    id: int
    symbol: str
    exchange: str
    company_name: str
    side: str
    order_type: str
    product_type: str
    quantity: int
    filled_quantity: int
    limit_price: Decimal | None
    avg_fill_price: Decimal | None
    status: str
    rejection_reason: str | None
    placed_at: datetime


class TradeOut(BaseModel):
    id: int
    order_id: int
    symbol: str
    exchange: str
    side: str
    quantity: int
    execution_price: Decimal
    slippage_amount: Decimal
    fees_amount: Decimal
    net_amount: Decimal
    realized_pnl: Decimal | None
    executed_at: datetime


class PositionOut(BaseModel):
    id: int
    symbol: str
    exchange: str
    company_name: str
    product_type: str
    quantity: int
    reserved_sell_qty: int
    avg_entry_price: Decimal
    last_price: Decimal | None
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    market_value: Decimal


class LedgerOut(BaseModel):
    id: int
    entry_type: str
    amount: Decimal
    cash_balance_after: Decimal
    reserved_balance_after: Decimal
    description: str | None
    created_at: datetime


class PaperSummaryOut(BaseModel):
    cash_balance: Decimal
    reserved_balance: Decimal
    available_balance: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    equity: Decimal
    currency: str
    positions: List[PositionOut]
    open_orders: List[OrderOut]


class PositionRiskItemOut(BaseModel):
    symbol: str
    market_value: Decimal
    weight_pct: Decimal
    annualized_vol_pct: Decimal
    risk_level: str


class PortfolioRiskOut(BaseModel):
    equity_inr: Decimal
    exposure_inr: Decimal
    cash_buffer_pct: Decimal
    var_95_1d_inr: Decimal
    var_99_1d_inr: Decimal
    max_drawdown_pct: Decimal
    realized_pnl_inr: Decimal
    unrealized_pnl_inr: Decimal
    position_concentration: List[PositionRiskItemOut]
    methodology: str


class BacktestRequest(BaseModel):
    strategy_code: str = Field(..., min_length=2, max_length=64)
    symbol: str = Field(..., min_length=1, max_length=32)
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE|INDEX)$")
    timeframe: str = Field(default="1d", pattern="^(15m|1h|1d)$")
    period: str = Field(default="1y", pattern="^(3mo|6mo|1y|2y)$")
    initial_capital: Decimal = Field(default=Decimal("100000.0000"), ge=Decimal("1000"), le=Decimal("100000000"))
    params: Dict[str, Any] = Field(default_factory=dict)


class BacktestRunOut(BaseModel):
    id: int
    strategy_code: str
    strategy_name: str
    symbol: str
    exchange: str
    timeframe: str
    start_date: date
    end_date: date
    initial_capital: Decimal
    final_capital: Decimal
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: Decimal
    total_pnl: Decimal
    max_drawdown_pct: Decimal
    max_drawdown_inr: Decimal
    avg_profit: Decimal
    avg_loss: Decimal
    profit_factor: Decimal
    sharpe_ratio: Decimal
    equity_curve: List[Dict[str, Any]]
    trades_log: List[Dict[str, Any]]
    created_at: datetime


class DeployAlgoRequest(BaseModel):
    strategy_code: str = Field(..., min_length=2, max_length=64)
    symbol: str = Field(..., min_length=1, max_length=32)
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE|INDEX)$")
    mode: str = Field(default="INTRADAY", pattern="^(SCALPING|INTRADAY)$")
    timeframe: str = Field(default="5m", pattern="^(1m|5m|15m)$")
    max_position_qty: int = Field(default=10, ge=1, le=50000)
    max_daily_loss_inr: Decimal = Field(default=Decimal("5000.0000"), gt=0, le=Decimal("1000000"))
    params: Dict[str, Any] = Field(default_factory=dict)


class AlgoStrategyOut(BaseModel):
    id: int
    code: str
    name: str
    mode: str
    required_tier: str
    strategy_class: str
    default_params: Dict[str, Any]
    description: str


class AlgoDeploymentOut(BaseModel):
    id: int
    strategy_code: str
    strategy_name: str
    symbol: str
    exchange: str
    mode: str
    timeframe: str
    params: Dict[str, Any]
    max_position_qty: int
    max_daily_loss_inr: Decimal
    daily_realized_pnl: Decimal
    status: str
    last_signal_at: datetime | None
    last_error: str | None
    created_at: datetime


class CreateAlertRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE|INDEX)$")
    condition: str = Field(..., pattern="^(PRICE_ABOVE|PRICE_BELOW|PCT_GAIN_ABOVE|PCT_DROP_BELOW)$")
    target_value: Decimal = Field(..., gt=0)
    note: str | None = Field(default=None, max_length=255)


class AlertOut(BaseModel):
    id: int
    symbol: str
    exchange: str
    condition: str
    target_value: Decimal
    current_ltp: Decimal | None
    note: str | None
    is_active: bool
    triggered: bool
    triggered_price: Decimal | None
    triggered_at: datetime | None
    created_at: datetime


class CopilotChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=600)
    symbol: str | None = Field(default=None, max_length=32)
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE|INDEX)$")


class CopilotMessageOut(BaseModel):
    id: int
    role: str
    symbol: str | None
    content: str
    created_at: datetime
