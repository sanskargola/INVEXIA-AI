from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Any, Dict, List

from fastapi import HTTPException, status
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.market_hours import MarketStatus, get_market_session_status
from app.models.ai_algo import AlgoDeployment, AlgoMode, AlgoStrategy, BacktestRun, DeploymentStatus, RequiredTier
from app.models.market import Instrument, Timeframe
from app.models.trading import Position
from app.models.user import User
from app.providers import get_market_data_provider
from app.schemas.trading import (
    AlgoDeploymentOut,
    AlgoStrategyOut,
    BacktestRequest,
    BacktestRunOut,
    DeployAlgoRequest,
    PlaceOrderRequest,
)
from app.services.market_service import ensure_instrument, get_ohlcv_candles
from app.services.paper_broker_service import compute_indian_statutory_fees, place_and_fill_order
from app.services.technical_service import compute_indicators_dataframe

D4 = Decimal("0.0001")


def _qd(val: float | Decimal | int) -> Decimal:
    return Decimal(str(val)).quantize(D4, rounding=ROUND_HALF_UP)


@dataclass
class SignalDecision:
    action: str  # BUY | SELL | HOLD
    reason: str
    quantity: int


class BaseStrategy:
    """Shared strategy contract executed identically by Backtester and Live Algo Engine."""

    code: str = "BASE"

    def __init__(self, params: Dict[str, Any]):
        self.params = params or {}

    def generate_signal(
        self, bar_window: pd.DataFrame, ind_row: pd.Series, state: Dict[str, Any]
    ) -> SignalDecision:
        raise NotImplementedError


class RsiMeanReversionStrategy(BaseStrategy):
    code = "RSI_MEAN_REVERSION"

    def generate_signal(
        self, bar_window: pd.DataFrame, ind_row: pd.Series, state: Dict[str, Any]
    ) -> SignalDecision:
        qty = int(self.params.get("quantity", 10))
        oversold = float(self.params.get("oversold", 30))
        overbought = float(self.params.get("overbought", 70))
        rsi = ind_row.get("rsi_14")
        pos_qty = int(state.get("position_qty", 0))
        if rsi is None or pd.isna(rsi):
            return SignalDecision("HOLD", "RSI warmup", qty)
        if pos_qty == 0 and float(rsi) <= oversold:
            return SignalDecision("BUY", f"RSI(14)={float(rsi):.2f} <= {oversold}", qty)
        if pos_qty > 0 and float(rsi) >= overbought:
            return SignalDecision("SELL", f"RSI(14)={float(rsi):.2f} >= {overbought}", pos_qty)
        return SignalDecision("HOLD", "Neutral RSI regime", qty)


class MacdVwapMomentumStrategy(BaseStrategy):
    code = "MACD_VWAP_INTRADAY"

    def generate_signal(
        self, bar_window: pd.DataFrame, ind_row: pd.Series, state: Dict[str, Any]
    ) -> SignalDecision:
        qty = int(self.params.get("quantity", 15))
        rsi_min = float(self.params.get("rsi_min", 45))
        rsi_max = float(self.params.get("rsi_max", 72))
        stop_pct = float(self.params.get("stop_loss_pct", 1.0)) / 100.0
        target_pct = float(self.params.get("target_pct", 2.0)) / 100.0

        close_px = float(bar_window["close"].iloc[-1])
        pos_qty = int(state.get("position_qty", 0))
        entry_px = float(state.get("entry_price", 0.0))

        macd = ind_row.get("macd")
        macd_sig = ind_row.get("macd_signal")
        vwap = ind_row.get("vwap")
        rsi = ind_row.get("rsi_14")
        if any(pd.isna(v) for v in (macd, macd_sig, vwap, rsi) if v is not None):
            return SignalDecision("HOLD", "Indicator warmup", qty)
        if None in (macd, macd_sig, vwap, rsi):
            return SignalDecision("HOLD", "Indicator warmup", qty)

        if pos_qty > 0 and entry_px > 0:
            if close_px <= entry_px * (1.0 - stop_pct):
                return SignalDecision("SELL", "Stop-loss hit", pos_qty)
            if close_px >= entry_px * (1.0 + target_pct):
                return SignalDecision("SELL", "Target profit hit", pos_qty)
            if float(macd) < float(macd_sig):
                return SignalDecision("SELL", "MACD bearish crossover", pos_qty)

        if pos_qty == 0:
            if float(macd) > float(macd_sig) and close_px >= float(vwap) and rsi_min <= float(rsi) <= rsi_max:
                return SignalDecision("BUY", "MACD > Signal above VWAP", qty)
        return SignalDecision("HOLD", "No momentum alignment", qty)


class ScalperBracketStrategy(BaseStrategy):
    code = "SCALPER_BRACKET"

    def generate_signal(
        self, bar_window: pd.DataFrame, ind_row: pd.Series, state: Dict[str, Any]
    ) -> SignalDecision:
        qty = int(self.params.get("quantity", 25))
        fast_n = int(self.params.get("ema_fast", 5))
        slow_n = int(self.params.get("ema_slow", 13))
        target_bps = float(self.params.get("target_bps", 35)) / 10000.0
        sl_bps = float(self.params.get("stop_loss_bps", 20)) / 10000.0

        if len(bar_window) < max(fast_n, slow_n) + 2:
            return SignalDecision("HOLD", "EMA warmup", qty)

        closes = bar_window["close"].astype(float)
        ema_fast = closes.ewm(span=fast_n, adjust=False).mean()
        ema_slow = closes.ewm(span=slow_n, adjust=False).mean()
        px = float(closes.iloc[-1])
        pos_qty = int(state.get("position_qty", 0))
        entry_px = float(state.get("entry_price", 0.0))

        if pos_qty > 0 and entry_px > 0:
            if px >= entry_px * (1.0 + target_bps):
                return SignalDecision("SELL", "Scalp target hit", pos_qty)
            if px <= entry_px * (1.0 - sl_bps):
                return SignalDecision("SELL", "Scalp SL hit", pos_qty)
            if ema_fast.iloc[-1] < ema_slow.iloc[-1]:
                return SignalDecision("SELL", "Fast EMA cross down", pos_qty)

        if pos_qty == 0 and ema_fast.iloc[-2] <= ema_slow.iloc[-2] and ema_fast.iloc[-1] > ema_slow.iloc[-1]:
            return SignalDecision("BUY", "Fast EMA cross up", qty)
        return SignalDecision("HOLD", "Hold scalp state", qty)


class MlEnsembleSignalStrategy(BaseStrategy):
    code = "ML_ENSEMBLE_TREND"

    def generate_signal(
        self, bar_window: pd.DataFrame, ind_row: pd.Series, state: Dict[str, Any]
    ) -> SignalDecision:
        qty = int(self.params.get("quantity", 10))
        pos_qty = int(state.get("position_qty", 0))
        sma20 = ind_row.get("sma_20")
        sma50 = ind_row.get("sma_50")
        rsi = ind_row.get("rsi_14")
        macd_hist = ind_row.get("macd_hist")
        if any(v is None or pd.isna(v) for v in (sma20, sma50, rsi, macd_hist)):
            return SignalDecision("HOLD", "Feature warmup", qty)

        # Causal quantitative score aligned with ML ensemble bias
        bull = float(sma20) > float(sma50) and float(macd_hist) > 0 and 40 <= float(rsi) <= 68
        bear = float(sma20) < float(sma50) or float(rsi) >= 74
        if pos_qty == 0 and bull:
            return SignalDecision("BUY", "Trend + Momentum Ensemble Bullish", qty)
        if pos_qty > 0 and bear:
            return SignalDecision("SELL", "Trend / Overbought Exit", pos_qty)
        return SignalDecision("HOLD", "Awaiting regime shift", qty)


STRATEGY_REGISTRY: dict[str, type[BaseStrategy]] = {
    "RsiMeanReversionStrategy": RsiMeanReversionStrategy,
    "RSI_MEAN_REVERSION": RsiMeanReversionStrategy,
    "MacdVwapMomentumStrategy": MacdVwapMomentumStrategy,
    "MACD_VWAP_INTRADAY": MacdVwapMomentumStrategy,
    "ScalperBracketStrategy": ScalperBracketStrategy,
    "SCALPER_BRACKET": ScalperBracketStrategy,
    "MlEnsembleSignalStrategy": MlEnsembleSignalStrategy,
    "ML_ENSEMBLE_TREND": MlEnsembleSignalStrategy,
}


def instantiate_strategy(strategy: AlgoStrategy, custom_params: Dict[str, Any] | None = None) -> BaseStrategy:
    merged = {**(strategy.default_params_json or {}), **(custom_params or {})}
    cls = STRATEGY_REGISTRY.get(strategy.strategy_class) or STRATEGY_REGISTRY.get(strategy.code)
    if cls is None:
        raise HTTPException(status_code=400, detail=f"Strategy implementation missing for {strategy.code}.")
    return cls(merged)


def _timeframe_enum(tf: str) -> Timeframe:
    return {"1m": Timeframe.M1, "5m": Timeframe.M5, "15m": Timeframe.M15, "1h": Timeframe.H1, "1d": Timeframe.D1}[tf]


async def list_algo_strategies(db: AsyncSession) -> list[AlgoStrategyOut]:
    rows = list((await db.scalars(select(AlgoStrategy).order_by(AlgoStrategy.id.asc()))).all())
    return [
        AlgoStrategyOut(
            id=r.id,
            code=r.code,
            name=r.name,
            mode=r.mode.value,
            required_tier=r.required_tier.value,
            strategy_class=r.strategy_class,
            default_params=r.default_params_json or {},
            description=r.description,
        )
        for r in rows
    ]


async def execute_backtest(
    db: AsyncSession, user: User, payload: BacktestRequest, plan_code: str
) -> BacktestRunOut:
    """Zero-lookahead event-driven backtester: evaluate bar t close -> execute bar t+1 open."""
    strat_row = await db.scalar(select(AlgoStrategy).where(AlgoStrategy.code == payload.strategy_code))
    if strat_row is None:
        raise HTTPException(status_code=404, detail=f"Strategy '{payload.strategy_code}' not found.")
    if strat_row.required_tier == RequiredTier.PREMIUM and plan_code == "FREE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "UPGRADE_REQUIRED",
                "feature": "advanced_backtest",
                "message": "Pro plan is required for premium backtest strategies. RSI Mean Reversion is free.",
            },
        )

    provider = get_market_data_provider()
    inst, candles, _status = await get_ohlcv_candles(
        db=db,
        provider=provider,
        symbol=payload.symbol,
        interval=payload.timeframe,
        period=payload.period,
        exchange=payload.exchange,
    )
    if len(candles) < 60:
        raise HTTPException(status_code=422, detail="At least 60 adjusted OHLCV bars required to backtest.")

    frame = pd.DataFrame(
        [
            {
                "timestamp": c.timestamp,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "adj_close": float(c.adj_close or c.close),
                "volume": int(c.volume),
            }
            for c in candles
        ]
    ).sort_values("timestamp").reset_index(drop=True)

    ind_df = compute_indicators_dataframe(frame, payload.timeframe)
    strategy = instantiate_strategy(strat_row, payload.params)
    slippage_factor = float(get_settings().SLIPPAGE_BPS) / 10000.0
    from app.models.trading import OrderSide, ProductType

    cash = float(payload.initial_capital)
    pos_qty = 0
    entry_price = 0.0
    entry_time = ""
    pending_signal: SignalDecision | None = None
    trades_log: List[Dict[str, Any]] = []
    equity_curve: List[Dict[str, Any]] = []
    peak_eq = cash
    max_dd_pct = 0.0
    max_dd_inr = 0.0

    # Strict chronological bar loop (signal at t executes at t+1 open)
    for idx in range(len(frame)):
        row = frame.iloc[idx]
        ts_str = pd.Timestamp(row["timestamp"]).strftime("%Y-%m-%d %H:%M")

        if pending_signal is not None:
            open_px = float(row["open"])
            if pending_signal.action == "BUY" and pos_qty == 0:
                fill_px = open_px * (1.0 + slippage_factor)
                max_afford = int(cash // (fill_px * 1.002))
                qty = min(pending_signal.quantity, max_afford)
                if qty > 0:
                    notional = Decimal(str(fill_px * qty))
                    fees = float(compute_indian_statutory_fees(notional, ProductType.CNC, OrderSide.BUY))
                    cost = float(notional) + fees
                    if cash >= cost:
                        cash -= cost
                        pos_qty = qty
                        entry_price = fill_px
                        entry_time = ts_str
            elif pending_signal.action == "SELL" and pos_qty > 0:
                sell_qty = min(pos_qty, pending_signal.quantity)
                fill_px = open_px * (1.0 - slippage_factor)
                notional = Decimal(str(fill_px * sell_qty))
                fees = float(compute_indian_statutory_fees(notional, ProductType.CNC, OrderSide.SELL))
                proceeds = float(notional) - fees
                pnl = (fill_px - entry_price) * sell_qty - fees
                cash += proceeds
                trades_log.append(
                    {
                        "entry_at": entry_time,
                        "exit_at": ts_str,
                        "side": "LONG",
                        "quantity": sell_qty,
                        "entry_price": round(entry_price, 4),
                        "exit_price": round(fill_px, 4),
                        "fees_inr": round(fees, 4),
                        "pnl_inr": round(pnl, 4),
                        "reason": pending_signal.reason,
                    }
                )
                pos_qty = 0
                entry_price = 0.0
            pending_signal = None

        mark_px = float(row["close"])
        equity = cash + pos_qty * mark_px
        if equity > peak_eq:
            peak_eq = equity
        dd_inr = peak_eq - equity
        dd_pct = (dd_inr / peak_eq * 100.0) if peak_eq > 0 else 0.0
        max_dd_inr = max(max_dd_inr, dd_inr)
        max_dd_pct = max(max_dd_pct, dd_pct)
        equity_curve.append({"timestamp": ts_str, "equity": round(equity, 2)})

        if idx < len(frame) - 1:
            dec = strategy.generate_signal(
                frame.iloc[: idx + 1],
                ind_df.iloc[idx],
                {"position_qty": pos_qty, "entry_price": entry_price},
            )
            if dec.action in {"BUY", "SELL"}:
                pending_signal = dec

    # Liquidate remaining open position on final close for clean accounting
    if pos_qty > 0:
        last_row = frame.iloc[-1]
        close_px = float(last_row["close"])
        notional = Decimal(str(close_px * pos_qty))
        fees = float(compute_indian_statutory_fees(notional, ProductType.CNC, OrderSide.SELL))
        pnl = (close_px - entry_price) * pos_qty - fees
        cash += float(notional) - fees
        trades_log.append(
            {
                "entry_at": entry_time,
                "exit_at": pd.Timestamp(last_row["timestamp"]).strftime("%Y-%m-%d %H:%M"),
                "side": "LONG",
                "quantity": pos_qty,
                "entry_price": round(entry_price, 4),
                "exit_price": round(close_px, 4),
                "fees_inr": round(fees, 4),
                "pnl_inr": round(pnl, 4),
                "reason": "Final bar mark-to-market exit",
            }
        )

    final_capital = cash
    total_pnl = final_capital - float(payload.initial_capital)
    wins = [t["pnl_inr"] for t in trades_log if t["pnl_inr"] > 0]
    losses = [t["pnl_inr"] for t in trades_log if t["pnl_inr"] <= 0]
    win_rate = (len(wins) / len(trades_log) * 100.0) if trades_log else 0.0
    avg_profit = (sum(wins) / len(wins)) if wins else 0.0
    avg_loss = (abs(sum(losses)) / len(losses)) if losses else 0.0
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (2.0 if gross_profit > 0 else 0.0)

    eq_series = pd.Series([p["equity"] for p in equity_curve], dtype=float)
    eq_rets = eq_series.pct_change().dropna()
    sharpe = (
        float(eq_rets.mean() / eq_rets.std() * math.sqrt(252))
        if len(eq_rets) > 2 and float(eq_rets.std()) > 0
        else 0.0
    )

    run = BacktestRun(
        user_id=user.id,
        strategy_id=strat_row.id,
        instrument_id=inst.id,
        timeframe=_timeframe_enum(payload.timeframe),
        start_date=pd.Timestamp(frame["timestamp"].iloc[0]).date(),
        end_date=pd.Timestamp(frame["timestamp"].iloc[-1]).date(),
        initial_capital=_qd(payload.initial_capital),
        final_capital=_qd(final_capital),
        params_json=strategy.params,
        total_trades=len(trades_log),
        winning_trades=len(wins),
        losing_trades=len(losses),
        win_rate=_qd(win_rate),
        total_pnl=_qd(total_pnl),
        max_drawdown_pct=_qd(max_dd_pct),
        max_drawdown_inr=_qd(max_dd_inr),
        avg_profit=_qd(avg_profit),
        avg_loss=_qd(avg_loss),
        profit_factor=_qd(profit_factor),
        sharpe_ratio=_qd(sharpe),
        equity_curve_json=equity_curve,
        trades_log_json=trades_log,
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    return _backtest_out(run, strat_row, inst)


def _backtest_out(run: BacktestRun, strat: AlgoStrategy, inst: Instrument) -> BacktestRunOut:
    return BacktestRunOut(
        id=run.id,
        strategy_code=strat.code,
        strategy_name=strat.name,
        symbol=inst.symbol,
        exchange=inst.exchange.value,
        timeframe=run.timeframe.value,
        start_date=run.start_date,
        end_date=run.end_date,
        initial_capital=run.initial_capital,
        final_capital=run.final_capital,
        total_trades=run.total_trades,
        winning_trades=run.winning_trades,
        losing_trades=run.losing_trades,
        win_rate=run.win_rate,
        total_pnl=run.total_pnl,
        max_drawdown_pct=run.max_drawdown_pct,
        max_drawdown_inr=run.max_drawdown_inr,
        avg_profit=run.avg_profit,
        avg_loss=run.avg_loss,
        profit_factor=run.profit_factor,
        sharpe_ratio=run.sharpe_ratio,
        equity_curve=run.equity_curve_json or [],
        trades_log=run.trades_log_json or [],
        created_at=run.created_at,
    )


async def list_backtests(db: AsyncSession, user: User) -> list[BacktestRunOut]:
    rows = (
        await db.execute(
            select(BacktestRun, AlgoStrategy, Instrument)
            .join(AlgoStrategy, BacktestRun.strategy_id == AlgoStrategy.id)
            .join(Instrument, BacktestRun.instrument_id == Instrument.id)
            .where(BacktestRun.user_id == user.id)
            .order_by(BacktestRun.created_at.desc())
            .limit(25)
        )
    ).all()
    return [_backtest_out(run, strat, inst) for run, strat, inst in rows]


def _deployment_out(dep: AlgoDeployment, strat: AlgoStrategy, inst: Instrument) -> AlgoDeploymentOut:
    return AlgoDeploymentOut(
        id=dep.id,
        strategy_code=strat.code,
        strategy_name=strat.name,
        symbol=inst.symbol,
        exchange=inst.exchange.value,
        mode=dep.mode.value,
        timeframe=dep.timeframe.value,
        params=dep.params_json or {},
        max_position_qty=dep.max_position_qty,
        max_daily_loss_inr=dep.max_daily_loss_inr,
        daily_realized_pnl=dep.daily_realized_pnl,
        status=dep.status.value,
        last_signal_at=dep.last_signal_at,
        last_error=dep.last_error,
        created_at=dep.created_at,
    )


async def deploy_algo(db: AsyncSession, user: User, payload: DeployAlgoRequest, plan_code: str) -> AlgoDeploymentOut:
    strat = await db.scalar(select(AlgoStrategy).where(AlgoStrategy.code == payload.strategy_code))
    if strat is None:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    if strat.required_tier == RequiredTier.PREMIUM and plan_code == "FREE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "UPGRADE_REQUIRED", "feature": "algo_intraday", "message": "Pro plan required for premium algo deployment."},
        )
    provider = get_market_data_provider()
    inst = await ensure_instrument(db, provider, payload.symbol, payload.exchange)
    dep = AlgoDeployment(
        user_id=user.id,
        strategy_id=strat.id,
        instrument_id=inst.id,
        mode=AlgoMode(payload.mode),
        timeframe=_timeframe_enum(payload.timeframe),
        params_json={**(strat.default_params_json or {}), **(payload.params or {})},
        max_position_qty=payload.max_position_qty,
        max_daily_loss_inr=payload.max_daily_loss_inr,
        status=DeploymentStatus.ACTIVE,
    )
    db.add(dep)
    await db.commit()
    await db.refresh(dep)
    return _deployment_out(dep, strat, inst)


async def list_deployments(db: AsyncSession, user: User) -> list[AlgoDeploymentOut]:
    rows = (
        await db.execute(
            select(AlgoDeployment, AlgoStrategy, Instrument)
            .join(AlgoStrategy, AlgoDeployment.strategy_id == AlgoStrategy.id)
            .join(Instrument, AlgoDeployment.instrument_id == Instrument.id)
            .where(AlgoDeployment.user_id == user.id)
            .order_by(AlgoDeployment.created_at.desc())
        )
    ).all()
    return [_deployment_out(dep, strat, inst) for dep, strat, inst in rows]


async def update_deployment_status(
    db: AsyncSession, user: User, deployment_id: int, target_status: DeploymentStatus
) -> AlgoDeploymentOut:
    dep = await db.scalar(
        select(AlgoDeployment).where(AlgoDeployment.id == deployment_id, AlgoDeployment.user_id == user.id)
    )
    if dep is None:
        raise HTTPException(status_code=404, detail="Algo deployment not found.")
    dep.status = target_status
    await db.commit()
    await db.refresh(dep)
    strat = await db.scalar(select(AlgoStrategy).where(AlgoStrategy.id == dep.strategy_id))
    inst = await db.scalar(select(Instrument).where(Instrument.id == dep.instrument_id))
    assert strat and inst
    return _deployment_out(dep, strat, inst)


async def kill_all_deployments(db: AsyncSession, user: User) -> int:
    deps = list(
        (
            await db.scalars(
                select(AlgoDeployment).where(
                    AlgoDeployment.user_id == user.id,
                    AlgoDeployment.status.in_([DeploymentStatus.ACTIVE, DeploymentStatus.PAUSED]),
                )
            )
        ).all()
    )
    for d in deps:
        d.status = DeploymentStatus.KILLED
    await db.commit()
    return len(deps)


async def step_active_deployments(db: AsyncSession) -> int:
    """Evaluate active algo deployments using unified BaseStrategy with 15:15 IST square-off."""
    session = get_market_session_status()
    active_rows = (
        await db.execute(
            select(AlgoDeployment, AlgoStrategy, Instrument, User)
            .join(AlgoStrategy, AlgoDeployment.strategy_id == AlgoStrategy.id)
            .join(Instrument, AlgoDeployment.instrument_id == Instrument.id)
            .join(User, AlgoDeployment.user_id == User.id)
            .where(AlgoDeployment.status == DeploymentStatus.ACTIVE)
        )
    ).all()

    provider = get_market_data_provider()
    actions_taken = 0
    for dep, strat, inst, user in active_rows:
        # Enforce daily loss cap guardrail
        if dep.daily_realized_pnl <= -dep.max_daily_loss_inr:
            dep.status = DeploymentStatus.STOPPED
            dep.last_error = "Daily max loss guardrail breached."
            await db.commit()
            continue

        # Enforce mandatory 15:15 IST intraday auto square-off
        if dep.mode == AlgoMode.INTRADAY and session.is_auto_square_off_window:
            pos = await db.scalar(
                select(Position).where(Position.user_id == user.id, Position.instrument_id == inst.id)
            )
            if pos and pos.quantity > 0:
                await place_and_fill_order(
                    db,
                    user,
                    PlaceOrderRequest(
                        symbol=inst.symbol,
                        exchange=inst.exchange.value,
                        side="SELL",
                        order_type="MARKET",
                        product_type="MIS",
                        quantity=pos.quantity,
                    ),
                    algo_deployment_id=dep.id,
                )
            dep.status = DeploymentStatus.SQUARED_OFF
            dep.last_signal_at = datetime.now(timezone.utc).replace(tzinfo=None)
            await db.commit()
            actions_taken += 1
            continue

        if session.status != MarketStatus.LIVE:
            continue

        try:
            _inst, candles, _ = await get_ohlcv_candles(
                db=db, provider=provider, symbol=inst.symbol, interval=dep.timeframe.value, period="5d", exchange=inst.exchange.value
            )
            if len(candles) < 35:
                continue
            frame = pd.DataFrame(
                [
                    {
                        "timestamp": c.timestamp,
                        "open": float(c.open),
                        "high": float(c.high),
                        "low": float(c.low),
                        "close": float(c.close),
                        "adj_close": float(c.adj_close or c.close),
                        "volume": int(c.volume),
                    }
                    for c in candles
                ]
            ).sort_values("timestamp")
            ind_df = compute_indicators_dataframe(frame, dep.timeframe.value)
            pos = await db.scalar(
                select(Position).where(Position.user_id == user.id, Position.instrument_id == inst.id)
            )
            pos_qty = pos.quantity if pos else 0
            entry_px = float(pos.avg_entry_price) if pos else 0.0
            strategy = instantiate_strategy(strat, dep.params_json)
            decision = strategy.generate_signal(frame, ind_df.iloc[-1], {"position_qty": pos_qty, "entry_price": entry_px})
            bar_key = pd.Timestamp(frame["timestamp"].iloc[-1]).strftime("%Y%m%d%H%M")

            if decision.action == "BUY" and pos_qty < dep.max_position_qty:
                qty = min(decision.quantity, dep.max_position_qty - pos_qty)
                if qty > 0:
                    await place_and_fill_order(
                        db,
                        user,
                        PlaceOrderRequest(
                            symbol=inst.symbol,
                            exchange=inst.exchange.value,
                            side="BUY",
                            order_type="MARKET",
                            product_type="MIS" if dep.mode == AlgoMode.INTRADAY else "CNC",
                            quantity=qty,
                            idempotency_key=f"algo-{dep.id}-{bar_key}-BUY",
                        ),
                        algo_deployment_id=dep.id,
                    )
                    dep.last_signal_at = datetime.now(timezone.utc).replace(tzinfo=None)
                    actions_taken += 1
            elif decision.action == "SELL" and pos_qty > 0:
                await place_and_fill_order(
                    db,
                    user,
                    PlaceOrderRequest(
                        symbol=inst.symbol,
                        exchange=inst.exchange.value,
                        side="SELL",
                        order_type="MARKET",
                        product_type="MIS" if dep.mode == AlgoMode.INTRADAY else "CNC",
                        quantity=min(pos_qty, decision.quantity),
                        idempotency_key=f"algo-{dep.id}-{bar_key}-SELL",
                    ),
                    algo_deployment_id=dep.id,
                )
                dep.last_signal_at = datetime.now(timezone.utc).replace(tzinfo=None)
                actions_taken += 1
            await db.commit()
        except Exception as exc:
            dep.last_error = str(exc)[:250]
            await db.commit()

    return actions_taken
