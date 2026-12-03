from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, rate_limit
from app.models.user import Subscription, SubscriptionPlan, SubscriptionStatus, User
from app.services.ml_forecast_service import (
    available_models,
    ensemble_predict_symbol,
    list_symbol_evaluations,
    predict_symbol,
    train_symbol,
)

router = APIRouter(prefix="/api/v1/predictions", tags=["Predictions"])


async def _plan_code(db: AsyncSession, user: User) -> str:
    plan = await db.scalar(
        select(SubscriptionPlan)
        .join(Subscription, Subscription.plan_id == SubscriptionPlan.id)
        .where(
            Subscription.user_id == user.id,
            Subscription.status == SubscriptionStatus.ACTIVE,
        )
        .order_by(Subscription.created_at.desc())
        .limit(1)
    )
    return plan.code if plan else "FREE"


@router.get("/models")
async def list_models(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return {"models": available_models(await _plan_code(db, current_user))}


@router.get("/{symbol}/ensemble")
async def get_ensemble_prediction(
    symbol: str,
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    include_deep: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan = await _plan_code(db, current_user)
    return await ensemble_predict_symbol(db, symbol, exchange, plan, include_deep_models=include_deep)


@router.get("/{symbol}/evaluations")
async def get_model_evaluations(
    symbol: str,
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_symbol_evaluations(db, symbol, exchange)


@router.get("/{symbol}")
async def get_prediction(
    symbol: str,
    model: str = Query(default="linear_regression"),
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan = await _plan_code(db, current_user)
    return await predict_symbol(db, symbol, model, exchange, plan, auto_train=True)


@router.post("/{symbol}/train", dependencies=[Depends(rate_limit("ml-train", 8, 60))])
async def train_prediction_model(
    symbol: str,
    model: str = Query(default="linear_regression"),
    exchange: str = Query(default="NSE", pattern="^(NSE|BSE|INDEX)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan = await _plan_code(db, current_user)
    return await train_symbol(db, symbol, model, exchange, plan)
