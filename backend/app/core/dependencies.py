from datetime import datetime, timezone
import time
import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.redis_client import get_redis
from app.core.security import decode_access_token
from app.models.user import Subscription, SubscriptionPlan, SubscriptionStatus, User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def rate_limit(scope: str, max_requests: int, window_seconds: int):
    """Redis sliding-window rate limiter dependency."""

    async def _limiter(request: Request) -> None:
        redis = get_redis()
        client_ip = request.client.host if request.client else "unknown"
        key = f"invexia:rl:{scope}:{client_ip}"
        now_ms = int(time.time() * 1000)
        window_start = now_ms - (window_seconds * 1000)
        member = f"{now_ms}:{uuid.uuid4().hex[:8]}"

        pipe = redis.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zadd(key, {member: now_ms})
        pipe.zcard(key)
        pipe.expire(key, window_seconds + 1)
        _, _, count, _ = await pipe.execute()

        if int(count) > max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded for {scope}. Please retry shortly.",
            )

    return _limiter


def require_feature(feature_key: str):
    """Enforce subscription plan entitlements centrally."""

    async def _checker(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        stmt = (
            select(SubscriptionPlan)
            .join(Subscription, Subscription.plan_id == SubscriptionPlan.id)
            .where(
                Subscription.user_id == current_user.id,
                Subscription.status == SubscriptionStatus.ACTIVE,
                (Subscription.ends_at.is_(None)) | (Subscription.ends_at >= now),
            )
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
        plan = await db.scalar(stmt)
        if plan is None:
            plan = await db.scalar(
                select(SubscriptionPlan).where(SubscriptionPlan.code == "FREE")
            )
        features = (plan.features_json or {}) if plan else {}
        if not bool(features.get(feature_key, False)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "UPGRADE_REQUIRED",
                    "feature": feature_key,
                    "message": f"Active Premium subscription required for '{feature_key}'.",
                },
            )
        return current_user

    return _checker

