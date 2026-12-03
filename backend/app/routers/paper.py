from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, rate_limit
from app.models.user import User
from app.schemas.trading import (
    CashTransferRequest,
    LedgerOut,
    OrderOut,
    PaperSummaryOut,
    PlaceOrderRequest,
    PortfolioRiskOut,
    TradeOut,
)
from app.services.paper_broker_service import (
    adjust_virtual_cash,
    cancel_order,
    close_position,
    compute_portfolio_risk,
    export_trades_csv,
    list_ledger,
    list_orders,
    list_trades,
    market_session_payload,
    match_open_limit_orders,
    paper_summary,
    place_and_fill_order,
)

router = APIRouter(prefix="/api/v1/paper", tags=["Paper Trading"])


@router.get("/summary", response_model=PaperSummaryOut)
async def get_paper_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await match_open_limit_orders(db)
    return await paper_summary(db, current_user)


@router.get("/orders", response_model=list[OrderOut])
async def get_orders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_orders(db, current_user)


@router.get("/trades", response_model=list[TradeOut])
async def get_trades(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_trades(db, current_user)


@router.get("/ledger", response_model=list[LedgerOut])
async def get_ledger(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_ledger(db, current_user)


@router.post("/orders", response_model=OrderOut, dependencies=[Depends(rate_limit("orders", 30, 60))])
async def create_order(
    payload: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await place_and_fill_order(db, current_user, payload)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
async def cancel_open_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await cancel_order(db, current_user, order_id)


@router.post("/positions/{position_id}/close", response_model=OrderOut)
async def close_open_position(
    position_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await close_position(db, current_user, position_id)


@router.post("/deposit", response_model=PaperSummaryOut)
async def deposit_cash(
    payload: CashTransferRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await adjust_virtual_cash(db, current_user, payload, is_deposit=True)


@router.post("/withdraw", response_model=PaperSummaryOut)
async def withdraw_cash(
    payload: CashTransferRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await adjust_virtual_cash(db, current_user, payload, is_deposit=False)


@router.get("/risk", response_model=PortfolioRiskOut)
async def get_portfolio_risk(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await compute_portfolio_risk(db, current_user)


@router.get("/report")
async def download_trades_report(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    csv_text = await export_trades_csv(db, current_user)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=invexia_paper_trades.csv"},
    )


@router.get("/session")
async def paper_session():
    return {"market_status": market_session_payload()}
