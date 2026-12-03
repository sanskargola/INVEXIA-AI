from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.trading import LedgerEntryType, VirtualAccount, VirtualLedger
from app.models.user import (
    RefreshToken,
    Subscription,
    SubscriptionPlan,
    SubscriptionStatus,
    User,
    UserRole,
)


async def register_user(
    db: AsyncSession,
    email: str,
    password: str,
    full_name: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[User, str, str]:
    normalized_email = email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    settings = get_settings()
    initial_capital = Decimal(settings.DEFAULT_VIRTUAL_CAPITAL_INR).quantize(Decimal("0.0001"))

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        role=UserRole.USER,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    account = VirtualAccount(
        user_id=user.id,
        currency="INR",
        cash_balance=initial_capital,
        reserved_balance=Decimal("0.0000"),
        realized_pnl=Decimal("0.0000"),
    )
    db.add(account)
    await db.flush()

    ledger_entry = VirtualLedger(
        account_id=account.id,
        entry_type=LedgerEntryType.INITIAL_GRANT,
        amount=initial_capital,
        cash_balance_before=Decimal("0.0000"),
        cash_balance_after=initial_capital,
        reserved_balance_before=Decimal("0.0000"),
        reserved_balance_after=Decimal("0.0000"),
        reference_type="ACCOUNT",
        reference_id=str(account.id),
        idempotency_key=f"initial-grant-{account.id}",
        description="Initial INR 100,000.00 paper trading balance",
    )
    db.add(ledger_entry)

    free_plan = await db.scalar(
        select(SubscriptionPlan).where(SubscriptionPlan.code == "FREE")
    )
    if free_plan is not None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        db.add(
            Subscription(
                user_id=user.id,
                plan_id=free_plan.id,
                status=SubscriptionStatus.ACTIVE,
                starts_at=now,
                ends_at=None,
                activation_ref=f"free-{user.id}-{uuid.uuid4().hex[:12]}",
            )
        )

    raw_refresh = generate_refresh_token()
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=expires_at,
            user_agent=user_agent[:255] if user_agent else None,
            ip_address=ip_address[:45] if ip_address else None,
        )
    )

    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(user.id, user.email, user.role.value)
    return user, access_token, raw_refresh


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[User, str, str]:
    normalized_email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    settings = get_settings()
    raw_refresh = generate_refresh_token()
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=expires_at,
            user_agent=user_agent[:255] if user_agent else None,
            ip_address=ip_address[:45] if ip_address else None,
        )
    )
    await db.commit()

    access_token = create_access_token(user.id, user.email, user.role.value)
    return user, access_token, raw_refresh


async def rotate_refresh_token(
    db: AsyncSession,
    raw_refresh_token: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[User, str, str]:
    token_hash = hash_refresh_token(raw_refresh_token)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    token_row = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    if token_row is None or token_row.revoked_at is not None or token_row.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid or expired.",
        )

    user = await db.scalar(select(User).where(User.id == token_row.user_id))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not active.",
        )

    token_row.revoked_at = now
    settings = get_settings()
    new_raw = generate_refresh_token()
    new_exp = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(new_raw),
            expires_at=new_exp,
            user_agent=user_agent[:255] if user_agent else None,
            ip_address=ip_address[:45] if ip_address else None,
        )
    )
    await db.commit()

    access_token = create_access_token(user.id, user.email, user.role.value)
    return user, access_token, new_raw


async def revoke_refresh_token(db: AsyncSession, raw_refresh_token: str | None) -> None:
    if not raw_refresh_token:
        return
    token_hash = hash_refresh_token(raw_refresh_token)
    token_row = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    if token_row is not None and token_row.revoked_at is None:
        token_row.revoked_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await db.commit()

