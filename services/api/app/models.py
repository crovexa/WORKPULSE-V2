"""SQLAlchemy models - the authoritative, tenant-scoped data model.

Every organization-owned record carries organization_id and is authorization
checked in the routers (tenant isolation).
"""
import datetime as dt

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"
    organization_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|suspended
    plan: Mapped[str] = mapped_column(String(30), default="trial")
    seat_limit: Mapped[int] = mapped_column(Integer, default=10)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    settings: Mapped[str] = mapped_column(Text, default="{}")
    address: Mapped[str] = mapped_column(Text, default="")

    users: Mapped[list["User"]] = relationship(back_populates="organization")
    employees: Mapped[list["Employee"]] = relationship(back_populates="organization")


class User(Base):
    __tablename__ = "users"
    user_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.organization_id"), nullable=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="hr")  # holder|hr|employee
    name: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|blocked
    mfa_secret: Mapped[str] = mapped_column(String(64), default="")     # TOTP base32
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    organization: Mapped[Organization] = relationship(back_populates="users")


class Employee(Base):
    __tablename__ = "employees"
    employee_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"))
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(255), default="")
    team: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|suspended
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    organization: Mapped[Organization] = relationship(back_populates="employees")
    devices: Mapped[list["Device"]] = relationship(back_populates="employee")


class Device(Base):
    __tablename__ = "devices"
    device_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"))
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.employee_id"), nullable=True)
    identity: Mapped[str] = mapped_column(String(150), unique=True, index=True)
    platform: Mapped[str] = mapped_column(String(20), default="windows")  # windows|linux|android
    model: Mapped[str] = mapped_column(String(120), default="")
    os_name: Mapped[str] = mapped_column(String(120), default="")
    agent_version: Mapped[str] = mapped_column(String(30), default="")
    status: Mapped[str] = mapped_column(String(20), default="online")  # online|offline|disabled
    last_seen: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    enrolled_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    employee: Mapped[Employee | None] = relationship(back_populates="devices")


class AgentEvent(Base):
    __tablename__ = "agent_events"
    event_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"))
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.device_id"), index=True)
    event_type: Mapped[str] = mapped_column(String(40))   # status|app_opened|agent_restarted
    ts: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, index=True)
    eid: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # idempotency
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")


class ApplicationSession(Base):
    __tablename__ = "application_sessions"
    session_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"))
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.device_id"), index=True)
    app: Mapped[str] = mapped_column(String(120))
    day: Mapped[str] = mapped_column(String(12), index=True)
    duration_secs: Mapped[int] = mapped_column(Integer, default=0)
    eid: Mapped[str] = mapped_column(String(64), unique=True, index=True)


class BrowserEvent(Base):
    __tablename__ = "browser_events"
    event_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"))
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.device_id"), index=True)
    ts: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, index=True)
    kind: Mapped[str] = mapped_column(String(10))         # search|page
    detail: Mapped[str] = mapped_column(String(300), default="")
    title: Mapped[str] = mapped_column(String(300), default="")
    eid: Mapped[str] = mapped_column(String(64), unique=True, index=True)


class Subscription(Base):
    __tablename__ = "subscriptions"
    subscription_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"), index=True)
    plan: Mapped[str] = mapped_column(String(30))
    seats: Mapped[int] = mapped_column(Integer)
    start: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    end: Mapped[dt.datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|expired|cancelled
    entitlement_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class Payment(Base):
    __tablename__ = "payments"
    payment_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"), index=True)
    provider: Mapped[str] = mapped_column(String(30))
    reference: Mapped[str] = mapped_column(String(120), index=True)   # provider order/txn id
    order_id: Mapped[str] = mapped_column(String(120), default="", index=True)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    currency: Mapped[str] = mapped_column(String(10), default="INR")
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|paid|failed|cancelled|refunded
    seats: Mapped[int] = mapped_column(Integer, default=0)
    plan: Mapped[str] = mapped_column(String(30), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    verified_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    # billing snapshot captured at purchase time (for the receipt/bill)
    billing_name: Mapped[str] = mapped_column(String(200), default="")
    billing_company: Mapped[str] = mapped_column(String(200), default="")
    billing_address: Mapped[str] = mapped_column(Text, default="")
    billing_email: Mapped[str] = mapped_column(String(255), default="")
    months: Mapped[int] = mapped_column(Integer, default=0)


class AgentRelease(Base):
    __tablename__ = "agent_releases"
    release_id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(20))     # windows|linux|android
    version: Mapped[str] = mapped_column(String(30))
    notes: Mapped[str] = mapped_column(Text, default="")
    object_key: Mapped[str] = mapped_column(String(300), default="")
    size: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    signature: Mapped[str] = mapped_column(String(300), default="")
    min_compatible: Mapped[str] = mapped_column(String(30), default="")
    staged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class AgentHealth(Base):
    __tablename__ = "agent_health"
    agent_id: Mapped[str] = mapped_column(String(150), primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"))
    platform: Mapped[str] = mapped_column(String(20), default="windows")
    version: Mapped[str] = mapped_column(String(30), default="")
    status: Mapped[str] = mapped_column(String(20), default="healthy")
    last_heartbeat: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    diagnostic: Mapped[str] = mapped_column(Text, default="")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    log_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(120), default="")
    action: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(String(150), default="")
    reason: Mapped[str] = mapped_column(String(255), default="")
    correlation_id: Mapped[str] = mapped_column(String(64), default="")
    ts: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, index=True)


class Report(Base):
    __tablename__ = "reports"
    report_id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.organization_id"))
    type: Mapped[str] = mapped_column(String(20))          # pdf|xlsx
    date_from: Mapped[str] = mapped_column(String(12), default="")
    date_to: Mapped[str] = mapped_column(String(12), default="")
    storage_key: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_by: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)