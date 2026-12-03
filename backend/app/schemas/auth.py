from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class VirtualAccountSummaryOut(BaseModel):
    cash_balance: Decimal
    reserved_balance: Decimal
    available_balance: Decimal
    realized_pnl: Decimal
    currency: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserOut


class TokenRefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int


class UserProfileResponse(BaseModel):
    user: UserOut
    virtual_account: VirtualAccountSummaryOut
    subscription_plan_code: str


class WatchlistAddRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE|INDEX)$")
    list_name: str = Field(default="Default", min_length=1, max_length=64)


class WatchlistItemOut(BaseModel):
    id: int
    instrument_id: int
    symbol: str
    exchange: str
    company_name: str
    list_name: str
    last_price: Decimal | None
    prev_close: Decimal | None
    pct_change: Decimal | None
    last_tick_at: datetime | None

