from __future__ import annotations

import csv
from decimal import Decimal, ROUND_HALF_UP
import io
import math
import uuid

from fastapi import HTTPException, status
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.market_hours import get_market_session_status
from app.models.market import Instrument
from app.models.trading import (
    LedgerEntryType,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    ProductType,
    Trade,
    VirtualAccount,
    VirtualLedger,
)
from app.models.user import User
from app.providers import get_market_data_provider
from app.schemas.trading import (
    CashTransferRequest,
    LedgerOut,
    OrderOut,
    PaperSummaryOut,
    PlaceOrderRequest,
    PortfolioRiskOut,
    PositionOut,
    PositionRiskItemOut,
    TradeOut,
)
from app.services.market_service import (
    ensure_instrument,
    fetch_and_persist_quote,
    get_ohlcv_candles,
    to_market_status_out,
)

MONEY = Decimal("0.0001")


def _q(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(MONEY, rounding=ROUND_HALF_UP)


def _apply_slippage(ltp: Decimal, side: OrderSide) -> Decimal:
    bps = Decimal(get_settings().SLIPPAGE_BPS)
    factor = bps / Decimal("10000")
    if side == OrderSide.BUY:
        return _q(ltp * (Decimal("1") + factor))
    return _q(ltp * (Decimal("1") - factor))


def compute_indian_statutory_fees(notional: Decimal, product: ProductType, side: OrderSide) -> Decimal:
    """Realistic Indian NSE equity fee estimate: brokerage, STT, NSE tx, SEBI, stamp, 18% GST."""
    if notional <= Decimal("0"):
        return Decimal("0.0000")
    brokerage = min(Decimal("20.0000"), _q(notional * Decimal("0.0003"))) if product == ProductType.MIS else Decimal("0.0000")
    if product == ProductType.MIS:
        stt = _q(notional * Decimal("0.00025")) if side == OrderSide.SELL else Decimal("0.0000")
        stamp = _q(notional * Decimal("0.00003")) if side == OrderSide.BUY else Decimal("0.0000")
    else:
        stt = _q(notional * Decimal("0.001"))
        stamp = _q(notional * Decimal("0.00015")) if side == OrderSide.BUY else Decimal("0.0000")
    tx_sebi = _q(notional * Decimal("0.0000335"))
    gst = _q((brokerage + tx_sebi) * Decimal("0.18"))
    return _q(brokerage + stt + stamp + tx_sebi + gst)


def _order_out(order: Order, inst: Instrument) -> OrderOut:
    return OrderOut(
        id=order.id,
        symbol=inst.symbol,
        exchange=inst.exchange.value,
        company_name=inst.company_name,
        side=order.side.value,
        order_type=order.order_type.value,
        product_type=order.product_type.value,
        quantity=order.quantity,
        filled_quantity=order.filled_quantity,
        limit_price=order.limit_price,
        avg_fill_price=order.avg_fill_price,
        status=order.status.value,
        rejection_reason=order.rejection_reason,
        placed_at=order.placed_at,
    )


async def _account_for_update(db: AsyncSession, user_id: int) -> VirtualAccount:
    account = await db.scalar(
        select(VirtualAccount).where(VirtualAccount.user_id == user_id).with_for_update()
    )
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Virtual account missing.")
    return account


async def _position_for_update(
    db: AsyncSession, user_id: int, instrument_id: int, product: ProductType
) -> Position | None:
    return await db.scalar(
        select(Position)
        .where(
            Position.user_id == user_id,
            Position.instrument_id == instrument_id,
            Position.product_type == product,
        )
        .with_for_update()
    )


async def _append_ledger(
    db: AsyncSession,
    account: VirtualAccount,
    entry_type: LedgerEntryType,
    amount: Decimal,
    cash_before: Decimal,
    cash_after: Decimal,
    reserved_before: Decimal,
    reserved_after: Decimal,
    reference_type: str,
    reference_id: str,
    idempotency_key: str,
    description: str,
) -> None:
    db.add(
        VirtualLedger(
            account_id=account.id,
            entry_type=entry_type,
            amount=amount,
            cash_balance_before=cash_before,
            cash_balance_after=cash_after,
            reserved_balance_before=reserved_before,
            reserved_balance_after=reserved_after,
            reference_type=reference_type,
            reference_id=reference_id,
            idempotency_key=idempotency_key,
            description=description,
        )
    )


async def _execute_fill(
    db: AsyncSession,
    account: VirtualAccount,
    order: Order,
    inst: Instrument,
    position: Position | None,
    fill_price: Decimal,
    ref_ltp: Decimal,
    release_hold: bool = False,
) -> None:
    """Apply an atomic BUY/SELL fill onto locked VirtualAccount, Position, Trade & VirtualLedger."""
    notional = _q(fill_price * order.quantity)
    fees = compute_indian_statutory_fees(notional, order.product_type, order.side)
    cash_before = account.cash_balance
    reserved_before = account.reserved_balance

    if release_hold and order.side == OrderSide.BUY and order.reserved_amount > Decimal("0"):
        account.reserved_balance = max(Decimal("0.0000"), _q(account.reserved_balance - order.reserved_amount))
    if release_hold and order.side == OrderSide.SELL and position is not None:
        position.reserved_sell_qty = max(0, position.reserved_sell_qty - order.quantity)

    if order.side == OrderSide.BUY:
        total_cost = _q(notional + fees)
        available = _q(account.cash_balance - account.reserved_balance)
        if available < total_cost:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = "Insufficient available cash (including statutory charges)."
            return
        account.cash_balance = _q(account.cash_balance - total_cost)
        if position is None:
            position = Position(
                user_id=order.user_id,
                account_id=account.id,
                instrument_id=inst.id,
                product_type=order.product_type,
                quantity=0,
                reserved_sell_qty=0,
                avg_entry_price=Decimal("0.0000"),
                realized_pnl=Decimal("0.0000"),
            )
            db.add(position)
            await db.flush()
        new_qty = position.quantity + order.quantity
        weighted = (position.avg_entry_price * position.quantity) + total_cost
        position.avg_entry_price = _q(weighted / Decimal(new_qty)) if new_qty > 0 else Decimal("0.0000")
        position.quantity = new_qty
        ledger_type = LedgerEntryType.TRADE_DEBIT
        description = f"BUY {order.quantity} {inst.symbol} @ {fill_price} (fees {fees})"
        realized = None
        net_amount = _q(-total_cost)
    else:
        held = 0 if position is None else position.quantity
        if held < order.quantity or position is None:
            order.status = OrderStatus.REJECTED
            order.rejection_reason = "Insufficient quantity to sell."
            return
        net_credit = _q(notional - fees)
        realized = _q((fill_price - position.avg_entry_price) * order.quantity - fees)
        position.quantity -= order.quantity
        position.realized_pnl = _q(position.realized_pnl + realized)
        account.cash_balance = _q(account.cash_balance + net_credit)
        account.realized_pnl = _q(account.realized_pnl + realized)
        if position.quantity == 0:
            position.avg_entry_price = Decimal("0.0000")
        ledger_type = LedgerEntryType.TRADE_CREDIT
        description = f"SELL {order.quantity} {inst.symbol} @ {fill_price} (fees {fees})"
        net_amount = net_credit

    order.filled_quantity = order.quantity
    order.avg_fill_price = fill_price
    order.reserved_amount = Decimal("0.0000")
    order.status = OrderStatus.FILLED

    db.add(
        Trade(
            order_id=order.id,
            user_id=order.user_id,
            instrument_id=inst.id,
            side=order.side,
            quantity=order.quantity,
            execution_price=fill_price,
            slippage_amount=_q(abs(fill_price - ref_ltp) * order.quantity),
            fees_amount=fees,
            net_amount=net_amount,
            realized_pnl=realized,
        )
    )
    await _append_ledger(
        db=db,
        account=account,
        entry_type=ledger_type,
        amount=abs(net_amount),
        cash_before=cash_before,
        cash_after=account.cash_balance,
        reserved_before=reserved_before,
        reserved_after=account.reserved_balance,
        reference_type="ORDER",
        reference_id=str(order.id),
        idempotency_key=f"fill-{order.id}",
        description=description,
    )


async def place_and_fill_order(
    db: AsyncSession,
    user: User,
    payload: PlaceOrderRequest,
    algo_deployment_id: int | None = None,
) -> OrderOut:
    side = OrderSide(payload.side)
    order_type = OrderType(payload.order_type)
    product = ProductType(payload.product_type)
    if order_type == OrderType.LIMIT and payload.limit_price is None:
        raise HTTPException(status_code=400, detail="limit_price is required for LIMIT orders.")

    idempotency_key = payload.idempotency_key or f"ord-{user.id}-{uuid.uuid4().hex}"
    existing = await db.scalar(select(Order).where(Order.idempotency_key == idempotency_key))
    if existing is not None:
        inst_existing = await db.scalar(select(Instrument).where(Instrument.id == existing.instrument_id))
        if inst_existing:
            return _order_out(existing, inst_existing)

    provider = get_market_data_provider()
    inst = await ensure_instrument(db, provider, payload.symbol, payload.exchange)
    quote = await fetch_and_persist_quote(db, provider, inst.symbol, inst.exchange.value)
    fill_price: Decimal | None = _apply_slippage(quote.ltp, side)

    if order_type == OrderType.LIMIT:
        limit_px = _q(payload.limit_price)
        if side == OrderSide.BUY and fill_price > limit_px:
            fill_price = None
        elif side == OrderSide.SELL and fill_price < limit_px:
            fill_price = None

    account = await _account_for_update(db, user.id)
    position = await _position_for_update(db, user.id, inst.id, product)

    order = Order(
        user_id=user.id,
        account_id=account.id,
        instrument_id=inst.id,
        algo_deployment_id=algo_deployment_id,
        side=side,
        order_type=order_type,
        product_type=product,
        quantity=payload.quantity,
        filled_quantity=0,
        limit_price=_q(payload.limit_price) if payload.limit_price is not None else None,
        status=OrderStatus.PENDING,
        idempotency_key=idempotency_key,
    )
    db.add(order)
    await db.flush()

    if fill_price is None:
        if side == OrderSide.BUY:
            reserve = _q(_q(payload.limit_price) * payload.quantity)
            available = _q(account.cash_balance - account.reserved_balance)
            if available < reserve:
                order.status = OrderStatus.REJECTED
                order.rejection_reason = "Insufficient available cash to reserve limit buy."
                await db.commit()
                await db.refresh(order)
                return _order_out(order, inst)
            cash_before = account.cash_balance
            reserved_before = account.reserved_balance
            account.reserved_balance = _q(account.reserved_balance + reserve)
            order.reserved_amount = reserve
            order.status = OrderStatus.OPEN
            await _append_ledger(
                db,
                account,
                LedgerEntryType.ORDER_HOLD,
                reserve,
                cash_before,
                account.cash_balance,
                reserved_before,
                account.reserved_balance,
                "ORDER",
                str(order.id),
                f"hold-{order.id}",
                f"Reserve for open LIMIT BUY {inst.symbol}",
            )
        else:
            sellable = 0 if position is None else position.quantity - position.reserved_sell_qty
            if sellable < payload.quantity or position is None:
                order.status = OrderStatus.REJECTED
                order.rejection_reason = "Insufficient unreserved shares to place limit sell."
                await db.commit()
                await db.refresh(order)
                return _order_out(order, inst)
            position.reserved_sell_qty += payload.quantity
            order.status = OrderStatus.OPEN
        await db.commit()
        await db.refresh(order)
        return _order_out(order, inst)

    await _execute_fill(db, account, order, inst, position, fill_price, quote.ltp, release_hold=False)
    await db.commit()
    await db.refresh(order)
    return _order_out(order, inst)


async def cancel_order(db: AsyncSession, user: User, order_id: int) -> OrderOut:
    order = await db.scalar(
        select(Order).where(Order.id == order_id, Order.user_id == user.id).with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    inst = await db.scalar(select(Instrument).where(Instrument.id == order.instrument_id))
    if order.status not in {OrderStatus.OPEN, OrderStatus.PENDING}:
        raise HTTPException(status_code=400, detail=f"Cannot cancel order in status {order.status.value}.")

    account = await _account_for_update(db, user.id)
    if order.side == OrderSide.BUY and order.reserved_amount > Decimal("0"):
        cash_before = account.cash_balance
        reserved_before = account.reserved_balance
        release = order.reserved_amount
        account.reserved_balance = max(Decimal("0.0000"), _q(account.reserved_balance - release))
        order.reserved_amount = Decimal("0.0000")
        await _append_ledger(
            db,
            account,
            LedgerEntryType.ORDER_RELEASE,
            release,
            cash_before,
            account.cash_balance,
            reserved_before,
            account.reserved_balance,
            "ORDER",
            str(order.id),
            f"rel-{order.id}",
            f"Released reserve on cancelled LIMIT BUY {inst.symbol if inst else order.instrument_id}",
        )
    elif order.side == OrderSide.SELL:
        position = await _position_for_update(db, user.id, order.instrument_id, order.product_type)
        if position is not None:
            position.reserved_sell_qty = max(0, position.reserved_sell_qty - order.quantity)

    order.status = OrderStatus.CANCELLED
    await db.commit()
    await db.refresh(order)
    assert inst is not None
    return _order_out(order, inst)


async def close_position(db: AsyncSession, user: User, position_id: int) -> OrderOut:
    pos = await db.scalar(
        select(Position).where(Position.id == position_id, Position.user_id == user.id)
    )
    if pos is None or pos.quantity <= 0:
        raise HTTPException(status_code=404, detail="Open long position not found.")
    inst = await db.scalar(select(Instrument).where(Instrument.id == pos.instrument_id))
    if inst is None:
        raise HTTPException(status_code=404, detail="Instrument missing.")
    return await place_and_fill_order(
        db,
        user,
        PlaceOrderRequest(
            symbol=inst.symbol,
            exchange=inst.exchange.value,
            side="SELL",
            order_type="MARKET",
            product_type=pos.product_type.value,
            quantity=pos.quantity,
        ),
    )


async def adjust_virtual_cash(
    db: AsyncSession,
    user: User,
    payload: CashTransferRequest,
    is_deposit: bool,
) -> PaperSummaryOut:
    idem = payload.idempotency_key or f"{'dep' if is_deposit else 'wdr'}-{user.id}-{uuid.uuid4().hex}"
    existing = await db.scalar(select(VirtualLedger).where(VirtualLedger.idempotency_key == idem))
    if existing is not None:
        return await paper_summary(db, user)

    account = await _account_for_update(db, user.id)
    amount = _q(payload.amount)
    cash_before = account.cash_balance
    reserved_before = account.reserved_balance

    if is_deposit:
        account.cash_balance = _q(account.cash_balance + amount)
        etype = LedgerEntryType.DEPOSIT
        desc = payload.note or f"Virtual cash deposit +{amount} INR"
    else:
        available = _q(account.cash_balance - account.reserved_balance)
        if available < amount:
            raise HTTPException(status_code=400, detail="Insufficient available cash to withdraw.")
        account.cash_balance = _q(account.cash_balance - amount)
        etype = LedgerEntryType.WITHDRAWAL
        desc = payload.note or f"Virtual cash withdrawal -{amount} INR"

    await _append_ledger(
        db,
        account,
        etype,
        amount,
        cash_before,
        account.cash_balance,
        reserved_before,
        account.reserved_balance,
        "TRANSFER",
        str(account.id),
        idem,
        desc,
    )
    await db.commit()
    return await paper_summary(db, user)


async def match_open_limit_orders(db: AsyncSession) -> int:
    """Check OPEN limit orders against live market prices and fill matching ones atomically."""
    open_orders = list(
        (await db.scalars(select(Order).where(Order.status == OrderStatus.OPEN).limit(100))).all()
    )
    if not open_orders:
        return 0
    provider = get_market_data_provider()
    filled = 0
    for ord_row in open_orders:
        order = await db.scalar(select(Order).where(Order.id == ord_row.id).with_for_update())
        if order is None or order.status != OrderStatus.OPEN:
            continue
        inst = await db.scalar(select(Instrument).where(Instrument.id == order.instrument_id))
        if inst is None or order.limit_price is None:
            continue
        try:
            quote = await fetch_and_persist_quote(db, provider, inst.symbol, inst.exchange.value)
        except Exception:
            continue
        fill_px = _apply_slippage(quote.ltp, order.side)
        trigger = (
            (order.side == OrderSide.BUY and fill_px <= order.limit_price)
            or (order.side == OrderSide.SELL and fill_px >= order.limit_price)
        )
        if not trigger:
            continue
        account = await _account_for_update(db, order.user_id)
        position = await _position_for_update(db, order.user_id, inst.id, order.product_type)
        await _execute_fill(db, account, order, inst, position, fill_px, quote.ltp, release_hold=True)
        await db.commit()
        if order.status == OrderStatus.FILLED:
            filled += 1
    return filled


async def list_orders(db: AsyncSession, user: User) -> list[OrderOut]:
    rows = (
        await db.execute(
            select(Order, Instrument)
            .join(Instrument, Order.instrument_id == Instrument.id)
            .where(Order.user_id == user.id)
            .order_by(Order.placed_at.desc())
            .limit(100)
        )
    ).all()
    return [_order_out(order, inst) for order, inst in rows]


async def list_trades(db: AsyncSession, user: User) -> list[TradeOut]:
    rows = (
        await db.execute(
            select(Trade, Instrument)
            .join(Instrument, Trade.instrument_id == Instrument.id)
            .where(Trade.user_id == user.id)
            .order_by(Trade.executed_at.desc())
            .limit(100)
        )
    ).all()
    return [
        TradeOut(
            id=t.id,
            order_id=t.order_id,
            symbol=inst.symbol,
            exchange=inst.exchange.value,
            side=t.side.value,
            quantity=t.quantity,
            execution_price=t.execution_price,
            slippage_amount=t.slippage_amount,
            fees_amount=t.fees_amount,
            net_amount=t.net_amount,
            realized_pnl=t.realized_pnl,
            executed_at=t.executed_at,
        )
        for t, inst in rows
    ]


async def paper_summary(db: AsyncSession, user: User) -> PaperSummaryOut:
    account = await db.scalar(select(VirtualAccount).where(VirtualAccount.user_id == user.id))
    if account is None:
        raise HTTPException(status_code=404, detail="Virtual account missing.")
    provider = get_market_data_provider()
    pos_rows = (
        await db.execute(
            select(Position, Instrument)
            .join(Instrument, Position.instrument_id == Instrument.id)
            .where(Position.user_id == user.id, Position.quantity != 0)
        )
    ).all()
    positions: list[PositionOut] = []
    unrealized = Decimal("0.0000")
    for pos, inst in pos_rows:
        try:
            quote = await fetch_and_persist_quote(db, provider, inst.symbol, inst.exchange.value)
            last = quote.ltp
        except Exception:
            last = inst.last_price
        last_px = last or pos.avg_entry_price
        upnl = _q((last_px - pos.avg_entry_price) * pos.quantity)
        unrealized = _q(unrealized + upnl)
        positions.append(
            PositionOut(
                id=pos.id,
                symbol=inst.symbol,
                exchange=inst.exchange.value,
                company_name=inst.company_name,
                product_type=pos.product_type.value,
                quantity=pos.quantity,
                reserved_sell_qty=pos.reserved_sell_qty,
                avg_entry_price=pos.avg_entry_price,
                last_price=last_px,
                unrealized_pnl=upnl,
                realized_pnl=pos.realized_pnl,
                market_value=_q(last_px * pos.quantity),
            )
        )
    open_orders = [
        o
        for o in await list_orders(db, user)
        if o.status in {"OPEN", "PENDING", "PARTIALLY_FILLED"}
    ]
    available = _q(account.cash_balance - account.reserved_balance)
    total_market = sum((p.market_value for p in positions), Decimal("0.0000"))
    return PaperSummaryOut(
        cash_balance=account.cash_balance,
        reserved_balance=account.reserved_balance,
        available_balance=available,
        realized_pnl=account.realized_pnl,
        unrealized_pnl=unrealized,
        equity=_q(account.cash_balance + total_market),
        currency=account.currency,
        positions=positions,
        open_orders=open_orders,
    )


async def list_ledger(db: AsyncSession, user: User) -> list[LedgerOut]:
    account = await db.scalar(select(VirtualAccount).where(VirtualAccount.user_id == user.id))
    if account is None:
        return []
    rows = list(
        (
            await db.scalars(
                select(VirtualLedger)
                .where(VirtualLedger.account_id == account.id)
                .order_by(VirtualLedger.created_at.desc())
                .limit(100)
            )
        ).all()
    )
    return [
        LedgerOut(
            id=row.id,
            entry_type=row.entry_type.value,
            amount=row.amount,
            cash_balance_after=row.cash_balance_after,
            reserved_balance_after=row.reserved_balance_after,
            description=row.description,
            created_at=row.created_at,
        )
        for row in rows
    ]


async def compute_portfolio_risk(db: AsyncSession, user: User) -> PortfolioRiskOut:
    """Compute parametric VaR (95% / 99%), concentration, and ledger drawdown from live history."""
    summary = await paper_summary(db, user)
    equity = summary.equity if summary.equity > Decimal("0") else Decimal("1.0000")
    exposure = sum((p.market_value for p in summary.positions), Decimal("0.0000"))
    cash_buffer = _q((summary.available_balance / equity) * Decimal("100"))

    provider = get_market_data_provider()
    conc: list[PositionRiskItemOut] = []
    returns_matrix: list[np.ndarray] = []
    weights_vec: list[float] = []

    for p in summary.positions:
        weight = (p.market_value / exposure) if exposure > Decimal("0") else Decimal("0")
        weight_pct = _q(weight * Decimal("100"))
        ann_vol = Decimal("0.0000")
        try:
            _inst, candles, _st = await get_ohlcv_candles(
                db=db, provider=provider, symbol=p.symbol, interval="1d", period="6mo", exchange=p.exchange
            )
            closes = np.array([float(c.adj_close or c.close) for c in candles], dtype=float)
            if len(closes) >= 10:
                log_ret = np.diff(np.log(np.maximum(closes, 1e-8)))
                ann_vol = _q(float(np.std(log_ret, ddof=1) * math.sqrt(252) * 100.0))
                returns_matrix.append(log_ret[-60:])
                weights_vec.append(float(p.market_value))
        except Exception:
            pass
        risk_lvl = "CRITICAL" if weight_pct > Decimal("40") else "WARNING" if weight_pct > Decimal("25") else "OK"
        conc.append(
            PositionRiskItemOut(
                symbol=p.symbol,
                market_value=p.market_value,
                weight_pct=weight_pct,
                annualized_vol_pct=ann_vol,
                risk_level=risk_lvl,
            )
        )

    var_95 = Decimal("0.0000")
    var_99 = Decimal("0.0000")
    if returns_matrix and exposure > Decimal("0"):
        min_len = min(len(r) for r in returns_matrix)
        if min_len >= 5:
            mat = np.vstack([r[-min_len:] for r in returns_matrix])
            w_arr = np.array(weights_vec, dtype=float)
            cov = np.cov(mat) if mat.shape[0] > 1 else np.array([[float(np.var(mat[0], ddof=1))]])
            port_std = float(math.sqrt(max(0.0, float(w_arr @ cov @ w_arr.T))))
            var_95 = _q(1.6449 * port_std)
            var_99 = _q(2.3263 * port_std)

    # Ledger-based historical cash + realized equity drawdown
    ledger = await list_ledger(db, user)
    max_dd_pct = Decimal("0.0000")
    if ledger:
        chronological = list(reversed(ledger))
        peak = float(chronological[0].cash_balance_after)
        max_dd = 0.0
        for row in chronological:
            val = float(row.cash_balance_after)
            if val > peak:
                peak = val
            if peak > 0:
                max_dd = max(max_dd, (peak - val) / peak * 100.0)
        max_dd_pct = _q(max_dd)

    return PortfolioRiskOut(
        equity_inr=summary.equity,
        exposure_inr=exposure,
        cash_buffer_pct=cash_buffer,
        var_95_1d_inr=var_95,
        var_99_1d_inr=var_99,
        max_drawdown_pct=max_dd_pct,
        realized_pnl_inr=summary.realized_pnl,
        unrealized_pnl_inr=summary.unrealized_pnl,
        position_concentration=conc,
        methodology="Variance-Covariance parametric 1D VaR over 6M adjusted daily log-returns",
    )


async def export_trades_csv(db: AsyncSession, user: User) -> str:
    trades = await list_trades(db, user)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["Trade ID", "Order ID", "Symbol", "Exchange", "Side", "Quantity", "Exec Price (INR)", "Slippage", "Fees (INR)", "Net Cashflow", "Realized PnL", "Executed At"]
    )
    for t in trades:
        writer.writerow(
            [
                t.id,
                t.order_id,
                t.symbol,
                t.exchange,
                t.side,
                t.quantity,
                str(t.execution_price),
                str(t.slippage_amount),
                str(t.fees_amount),
                str(t.net_amount),
                str(t.realized_pnl or "0.0000"),
                t.executed_at.isoformat(),
            ]
        )
    return buf.getvalue()


def market_session_payload() -> dict:
    return to_market_status_out(get_market_session_status()).model_dump()
