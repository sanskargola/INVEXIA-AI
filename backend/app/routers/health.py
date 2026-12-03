from fastapi import APIRouter, HTTPException, status

from app.core.database import verify_mysql_connection
from app.core.market_hours import get_market_session_status
from app.core.redis_client import verify_redis_connection
from app.services.market_service import to_market_status_out

router = APIRouter(prefix="/api/v1/health", tags=["Health"])


@router.get("")
async def health_check():
    try:
        mysql_version = await verify_mysql_connection()
        await verify_redis_connection()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Dependency health check failed: {exc}",
        )

    session = get_market_session_status()
    return {
        "status": "ok",
        "mysql": {"status": "ok", "version": mysql_version},
        "redis": {"status": "ok"},
        "market_status": to_market_status_out(session).model_dump(),
    }

