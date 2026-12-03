from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import List
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.market import Instrument, Watchlist
from app.models.trading import VirtualAccount
from app.models.user import Subscription, SubscriptionPlan, SubscriptionStatus, User
from app.providers import get_market_data_provider
from app.schemas.auth import (
    UserOut,
    UserProfileResponse,
    VirtualAccountSummaryOut,
    WatchlistAddRequest,
    WatchlistItemOut,
)
from app.services.market_service import ensure_instrument, fetch_and_persist_quote

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.get("/me", response_model=UserProfileResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    account = await db.scalar(
        select(VirtualAccount).where(VirtualAccount.user_id == current_user.id)
    )
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Virtual account missing.",
        )

    plan = await db.scalar(
        select(SubscriptionPlan)
        .join(Subscription, Subscription.plan_id == SubscriptionPlan.id)
        .where(
            Subscription.user_id == current_user.id,
            Subscription.status == SubscriptionStatus.ACTIVE,
        )
        .order_by(Subscription.created_at.desc())
        .limit(1)
    )
    plan_code = plan.code if plan else "FREE"
    available = (account.cash_balance - account.reserved_balance).quantize(Decimal("0.0001"))

    return UserProfileResponse(
        user=UserOut.model_validate(current_user),
        virtual_account=VirtualAccountSummaryOut(
            cash_balance=account.cash_balance,
            reserved_balance=account.reserved_balance,
            available_balance=available,
            realized_pnl=account.realized_pnl,
            currency=account.currency,
        ),
        subscription_plan_code=plan_code,
    )


@router.get("/watchlist", response_model=List[WatchlistItemOut])
async def get_watchlist(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(Watchlist, Instrument)
            .join(Instrument, Watchlist.instrument_id == Instrument.id)
            .where(Watchlist.user_id == current_user.id)
            .order_by(Watchlist.created_at.desc())
        )
    ).all()

    items: List[WatchlistItemOut] = []
    for wl, inst in rows:
        pct: Decimal | None = None
        if inst.last_price is not None and inst.prev_close and inst.prev_close > 0:
            pct = (((inst.last_price - inst.prev_close) / inst.prev_close) * Decimal("100")).quantize(
                Decimal("0.0001")
            )
        items.append(
            WatchlistItemOut(
                id=wl.id,
                instrument_id=inst.id,
                symbol=inst.symbol,
                exchange=inst.exchange.value,
                company_name=inst.company_name,
                list_name=wl.list_name,
                last_price=inst.last_price,
                prev_close=inst.prev_close,
                pct_change=pct,
                last_tick_at=inst.last_tick_at,
            )
        )
    return items


@router.post("/watchlist", response_model=WatchlistItemOut, status_code=status.HTTP_201_CREATED)
async def add_to_watchlist(
    payload: WatchlistAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    provider = get_market_data_provider()
    inst = await ensure_instrument(db, provider, payload.symbol, payload.exchange)
    quote = await fetch_and_persist_quote(db, provider, inst.symbol, inst.exchange.value)

    existing = await db.scalar(
        select(Watchlist).where(
            and_(
                Watchlist.user_id == current_user.id,
                Watchlist.list_name == payload.list_name,
                Watchlist.instrument_id == inst.id,
            )
        )
    )
    if existing is None:
        existing = Watchlist(
            user_id=current_user.id,
            instrument_id=inst.id,
            list_name=payload.list_name,
        )
        db.add(existing)
        await db.commit()
        await db.refresh(existing)

    return WatchlistItemOut(
        id=existing.id,
        instrument_id=inst.id,
        symbol=inst.symbol,
        exchange=inst.exchange.value,
        company_name=inst.company_name,
        list_name=existing.list_name,
        last_price=quote.ltp,
        prev_close=quote.prev_close,
        pct_change=quote.pct_change,
        last_tick_at=quote.timestamp,
    )


@router.delete("/watchlist/{instrument_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_watchlist(
    instrument_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.scalar(
        select(Watchlist).where(
            and_(
                Watchlist.user_id == current_user.id,
                Watchlist.instrument_id == instrument_id,
            )
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Watchlist entry not found.",
        )
    await db.delete(row)
    await db.commit()


class ActivatePlanRequest(BaseModel):
    plan_code: str = Field(..., pattern="^(FREE|PREMIUM_MONTHLY|PREMIUM_ANNUAL)$")


@router.get("/subscription/plans")
async def list_subscription_plans(db: AsyncSession = Depends(get_db)):
    rows = list((await db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.is_active == True))).all())
    return [
        {
            "code": p.code,
            "name": p.name,
            "price_inr": str(p.price_inr),
            "billing_cycle_days": p.billing_cycle_days,
            "features": p.features_json,
        }
        for p in rows
    ]


@router.post("/subscription/activate")
async def activate_subscription(
    payload: ActivatePlanRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan = await db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == payload.plan_code))
    if plan is None:
        raise HTTPException(status_code=404, detail="Subscription plan not found.")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    active_subs = list(
        (
            await db.scalars(
                select(Subscription).where(
                    Subscription.user_id == current_user.id,
                    Subscription.status == SubscriptionStatus.ACTIVE,
                )
            )
        ).all()
    )
    for sub in active_subs:
        sub.status = SubscriptionStatus.CANCELLED

    ends = now + timedelta(days=int(plan.billing_cycle_days)) if plan.code != "FREE" else None
    new_sub = Subscription(
        user_id=current_user.id,
        plan_id=plan.id,
        status=SubscriptionStatus.ACTIVE,
        starts_at=now,
        ends_at=ends,
        activation_ref=f"sub-{current_user.id}-{uuid.uuid4().hex[:10]}",
    )
    db.add(new_sub)
    await db.commit()
    return {
        "plan_code": plan.code,
        "name": plan.name,
        "status": "ACTIVE",
        "ends_at": ends.isoformat() if ends else None,
        "features": plan.features_json,
    }

