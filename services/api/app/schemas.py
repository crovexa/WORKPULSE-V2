"""Pydantic v2 schemas for request/response validation."""
import datetime as dt

from pydantic import BaseModel, EmailStr, Field


# ---- auth ----
class LoginIn(BaseModel):
    email: EmailStr
    password: str
    mfa_code: str = ""


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    mfa_required: bool = False


class MFASetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class MFAEnableIn(BaseModel):
    code: str


# ---- organization / holder ----
class OrgCreate(BaseModel):
    name: str
    plan: str = "trial"
    seat_limit: int = 10
    admin_email: EmailStr
    admin_password: str = Field(min_length=6)
    admin_name: str = ""


class OrgOut(BaseModel):
    organization_id: int
    name: str
    status: str
    plan: str
    seat_limit: int
    created_at: dt.datetime

    class Config:
        from_attributes = True


class OrgStatusIn(BaseModel):
    status: str  # active|suspended
    reason: str = ""


class AdminOut(BaseModel):
    user_id: int
    organization_id: int | None = None
    email: str
    name: str
    phone: str
    role: str
    status: str

    class Config:
        from_attributes = True


# ---- employees / devices ----
class EmployeeCreate(BaseModel):
    name: str
    email: str = ""
    team: str = ""


class EmployeeOut(BaseModel):
    employee_id: int
    organization_id: int
    name: str
    email: str
    team: str
    status: str

    class Config:
        from_attributes = True


class DeviceOut(BaseModel):
    device_id: int
    identity: str
    platform: str
    model: str
    os_name: str
    agent_version: str
    status: str
    last_seen: dt.datetime | None

    class Config:
        from_attributes = True


# ---- ingestion ----
class IngestRecord(BaseModel):
    eid: str = ""
    ts: str = ""
    kind: str = ""            # "" | url | event
    event: str = ""
    app: str = ""
    title: str = ""
    tab: str = ""
    secs: int = 0
    url: str = ""
    search: str = ""
    page: str = ""


class IngestIn(BaseModel):
    identity: str
    status: dict = {}
    records: list[IngestRecord] = []


# ---- subscription / payment ----
class QuoteIn(BaseModel):
    plan: str = "monthly"     # monthly|annual
    seats: int = 1


class QuoteOut(BaseModel):
    plan: str
    seats: int
    unit_price: float
    amount: float
    currency: str = "INR"
    term_days: int


class PaymentOut(BaseModel):
    payment_id: int
    organization_id: int
    provider: str
    reference: str
    amount: float
    currency: str
    status: str
    created_at: dt.datetime

    class Config:
        from_attributes = True


class CheckoutIn(BaseModel):
    plan: str = "monthly"
    seats: int = 1


class CheckoutOut(BaseModel):
    order_id: str
    amount: float
    currency: str
    provider: str
    checkout_url: str = ""


# ---- releases ----
class ReleaseCreate(BaseModel):
    platform: str
    version: str
    notes: str = ""
    object_key: str = ""
    size: int = 0
    sha256: str = ""
    signature: str = ""
    min_compatible: str = ""
    staged: bool = False


class ReleaseOut(ReleaseCreate):
    release_id: int
    created_at: dt.datetime

    class Config:
        from_attributes = True


class AuditOut(BaseModel):
    log_id: int
    actor: str
    action: str
    target: str
    reason: str
    ts: dt.datetime

    class Config:
        from_attributes = True