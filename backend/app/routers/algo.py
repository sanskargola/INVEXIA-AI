from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, rate_limit
from app.models.ai_algo import DeploymentStatus
from app.models.user import Subscription, SubscriptionPlan, SubscriptionStatus, User
from app.schemas.trading import (
    AlgoDeploymentOut,
    AlgoStrategyOut,
    BacktestRequest,
    BacktestRunOut,
    DeployAlgoRequest,
)
from app.services.strategy_engine import (
    deploy_algo,
    execute_backtest,
    kill_all_deployments,
    list_algo_strategies,
    list_backtests,
    list_deployments,
    update_deployment_status,
)

router = APIRouter(prefix="/api/v1/algo", tags=["Algo & Backtesting"])


async def _user_plan(db: AsyncSession, user: User) -> str:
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


@router.get("/strategies", response_model=list[AlgoStrategyOut])
async def get_strategies(db: AsyncSession = Depends(get_db)):
    return await list_algo_strategies(db)


@router.post("/backtest", response_model=BacktestRunOut, dependencies=[Depends(rate_limit("backtest", 15, 60))])
async def run_backtest_endpoint(
    payload: BacktestRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan = await _user_plan(db, current_user)
    return await execute_backtest(db, current_user, payload, plan)


@router.get("/backtests", response_model=list[BacktestRunOut])
async def get_backtest_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_backtests(db, current_user)


@router.get("/deployments", response_model=list[AlgoDeploymentOut])
async def get_deployments(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_deployments(db, current_user)


@router.post("/deployments", response_model=AlgoDeploymentOut)
async def create_deployment(
    payload: DeployAlgoRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    plan = await _user_plan(db, current_user)
    return await deploy_algo(db, current_user, payload, plan)


@router.post("/deployments/{deployment_id}/pause", response_model=AlgoDeploymentOut)
async def pause_deployment(
    deployment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_deployment_status(db, current_user, deployment_id, DeploymentStatus.PAUSED)


@router.post("/deployments/{deployment_id}/resume", response_model=AlgoDeploymentOut)
async def resume_deployment(
    deployment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_deployment_status(db, current_user, deployment_id, DeploymentStatus.ACTIVE)


@router.post("/deployments/{deployment_id}/kill", response_model=AlgoDeploymentOut)
async def kill_deployment(
    deployment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_deployment_status(db, current_user, deployment_id, DeploymentStatus.KILLED)


@router.post("/deployments/kill-all")
async def emergency_kill_all(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    killed = await kill_all_deployments(db, current_user)
    return {"killed_count": killed, "status": "KILLED"}
