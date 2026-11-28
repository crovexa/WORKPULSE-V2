"""Holder control plane: organizations, admins, dashboard, block/unblock.

Holder manages organizations and operations - NOT unrestricted access to
customer employee activity. Every privileged action is audited.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, current_user, require_roles
from ..models import (
    AgentHealth,
    Device,
    Employee,
    Organization,
    Payment,
    Subscription,
    User,
)
from ..cache import cached
from ..schemas import AdminOut, OrgCreate, OrgOut, OrgStatusIn
from ..security import hash_password

router = APIRouter(prefix="/api/holder", tags=["holder"])


def _holder(user: User = Depends(require_roles("holder"))) -> User:
    return user


@cached(ttl=6.0)
def _dashboard_stats() -> dict:
    """Global holder stats. Cached briefly so the dashboard loads instantly
    instead of waiting on 8 separate TiDB round-trips every poll."""
    from ..database import SessionLocal
    db = SessionLocal()
    try:
        orgs = db.query(Organization).count()
        admins = db.query(User).filter(User.role == "hr").count()
        employees = db.query(Employee).count()
        devices = db.query(Device).count()
        online = db.query(Device).filter(Device.status == "online").count()
        active_subs = db.query(Subscription).filter(Subscription.status == "active").count()
        revenue = db.query(func.coalesce(func.sum(Payment.amount), 0.0))\
            .filter(Payment.status == "paid").scalar() or 0.0
        unhealthy = db.query(AgentHealth).filter(AgentHealth.status != "healthy").count()
        return {
            "organizations": orgs, "admins": admins, "employees": employees,
            "devices": devices, "devices_online": online,
            "active_subscriptions": active_subs, "revenue": revenue,
            "agents_unhealthy": unhealthy,
        }
    finally:
        db.close()


@cached(ttl=6.0)
def _orgs_list() -> list:
    from ..database import SessionLocal
    db = SessionLocal()
    try:
        rows = db.query(Organization).order_by(Organization.organization_id).all()
        return [
            {
                "organization_id": o.organization_id, "name": o.name,
                "status": o.status, "plan": o.plan, "seat_limit": o.seat_limit,
                "created_at": o.created_at,
            }
            for o in rows
        ]
    finally:
        db.close()


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _=Depends(_holder)):
    return _dashboard_stats()


@router.get("/organizations", response_model=list[OrgOut])
def list_orgs(db: Session = Depends(get_db), _=Depends(_holder)):
    return _orgs_list()


@router.post("/organizations", response_model=OrgOut)
def create_org(body: OrgCreate, db: Session = Depends(get_db), holder: User = Depends(_holder)):
    org = Organization(name=body.name, plan=body.plan, seat_limit=body.seat_limit)
    db.add(org)
    db.flush()
    admin = User(
        organization_id=org.organization_id, email=body.admin_email,
        password_hash=hash_password(body.admin_password), role="hr",
        name=body.admin_name or body.name, status="active",
    )
    db.add(admin)
    db.commit()
    db.refresh(org)
    audit(db, holder.email, "org.created", str(org.organization_id),
          organization_id=org.organization_id)
    return org


@router.patch("/organizations/{org_id}/status")
def set_org_status(org_id: int, body: OrgStatusIn, db: Session = Depends(get_db),
                   holder: User = Depends(_holder)):
    org = db.get(Organization, org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    if body.status not in ("active", "suspended"):
        raise HTTPException(status_code=400, detail="status must be active|suspended")
    org.status = body.status
    db.add(org)
    db.commit()
    audit(db, holder.email, "org.status", str(org_id), body.reason,
          organization_id=org_id)
    return {"ok": True, "organization_id": org_id, "status": org.status}


@router.get("/admins", response_model=list[AdminOut])
def list_admins(db: Session = Depends(get_db), _=Depends(_holder)):
    return db.query(User).filter(User.role.in_(["hr", "holder"]))\
        .order_by(User.user_id).all()


@router.get("/admins/{user_id}", response_model=AdminOut)
def get_admin(user_id: int, db: Session = Depends(get_db), _=Depends(_holder)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="Admin not found")
    return u


@router.patch("/admins/{user_id}/block")
def block_admin(user_id: int, body: OrgStatusIn, db: Session = Depends(get_db),
                holder: User = Depends(_holder)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="Admin not found")
    if u.role == "holder":
        raise HTTPException(status_code=400, detail="Cannot block a holder account")
    u.status = body.status if body.status in ("active", "blocked") else "blocked"
    db.add(u)
    db.commit()
    audit(db, holder.email, "admin.block" if u.status == "blocked" else "admin.unblock",
          str(user_id), body.reason, organization_id=u.organization_id)
    return {"ok": True, "user_id": user_id, "status": u.status}


@router.get("/maintenance")
def get_maintenance(_: User = Depends(_holder)):
    """Current maintenance state (persisted)."""
    from ..store import get_json
    st = get_json("maintenance", {"enabled": False, "scope": "", "window": ""})
    return st


@router.post("/maintenance")
def maintenance(body: dict, db: Session = Depends(get_db), holder: User = Depends(_holder)):
    """Authorized maintenance state - notice, scope, time window, audited.

    Persisted so all agents/admins see a consistent state. Toggling requires the
    holder role and is always written to the audit trail.
    """
    from ..store import set_json
    enabled = bool(body.get("enabled", True))
    scope = str(body.get("scope", "all"))[:80]
    window = str(body.get("window", ""))[:80]
    set_json("maintenance", {"enabled": enabled, "scope": scope, "window": window})
    audit(db, holder.email, "maintenance.on" if enabled else "maintenance.off",
          scope, window)
    return {"ok": True, "enabled": enabled, "scope": scope, "window": window}