from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.analytics import PriceAlert
from app.models.user import User
from app.schemas.trading import AlertOut, CreateAlertRequest
from app.services.analytics_service import create_price_alert, list_and_evaluate_alerts

router = APIRouter(prefix="/api/v1/alerts", tags=["Price Alerts"])


@router.get("", response_model=list[AlertOut])
async def get_alerts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_and_evaluate_alerts(db, current_user)


@router.post("", response_model=AlertOut, status_code=status.HTTP_201_CREATED)
async def add_alert(
    payload: CreateAlertRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await create_price_alert(db, current_user, payload)


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(
    alert_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await db.scalar(
        select(PriceAlert).where(PriceAlert.id == alert_id, PriceAlert.user_id == current_user.id)
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    await db.delete(row)
    await db.commit()
