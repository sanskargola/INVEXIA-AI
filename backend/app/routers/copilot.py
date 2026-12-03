from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, rate_limit, require_feature
from app.models.user import User
from app.schemas.trading import CopilotChatRequest, CopilotMessageOut
from app.services.analytics_service import list_copilot_history, run_copilot_chat

router = APIRouter(prefix="/api/v1/copilot", tags=["AI Copilot"])


@router.get("/history", response_model=list[CopilotMessageOut])
async def get_copilot_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_copilot_history(db, current_user)


@router.post(
    "/chat",
    response_model=CopilotMessageOut,
    dependencies=[Depends(rate_limit("copilot", 20, 60)), Depends(require_feature("ai_copilot"))],
)
async def chat_with_copilot(
    payload: CopilotChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await run_copilot_chat(db, current_user, payload)
