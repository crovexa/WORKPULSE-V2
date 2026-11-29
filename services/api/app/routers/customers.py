"""Customer self-service for the Telegram purchase bot.

Protected by a shared bot token (X-Bot-Token) so the bot can register new
purchasers and look up existing customers (by company / person / email) without
a user login. These endpoints never expose password hashes or secrets.
"""
import datetime as dt
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import or_, func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit
from ..models import Organization, Subscription, User
from ..security import hash_password

router = APIRouter(prefix="/api/customers", tags=["customers"])


def _require_bot(x_bot_token: str = Header(default="")) -> None:
    if not settings.bot_service_token or x_bot_token != settings.bot_service_token:
        raise HTTPException(status_code=401, detail="invalid bot token")


def _active_expiry(db: Session, org_id: int) -> str:
    sub = (db.query(Subscription)
           .filter(Subscription.organization_id == org_id,
                   Subscription.status == "active")
           .order_by(Subscription.subscription_id.desc()).first())
    if not sub or not sub.end:
        return ""
    end = sub.end
    if end.tzinfo is None:
        end = end.replace(tzinfo=dt.timezone.utc)
    return end.isoformat()


@router.post("/register")
def register(body: dict, db: Session = Depends(get_db),
             x_bot_token: str = Header(default="")):
    """Create a new organization + HR admin for a brand-new purchaser."""
    _require_bot(x_bot_token)
    name = str(body.get("name", "")).strip()[:200]
    company = str(body.get("company", "")).strip()[:200]
    address = str(body.get("address", "")).strip()[:1000]
    email = str(body.get("email", "")).strip().lower()[:255]
    phone = str(body.get("phone", "")).strip()[:40]
    if not (name and company and email):
        raise HTTPException(status_code=400,
                            detail="name, company and email are required")

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409,
                            detail="an account with that email already exists")

    org = Organization(name=company, address=address)
    db.add(org)
    db.flush()
    temp_pw = str(body.get("password", "")).strip() or secrets.token_urlsafe(9)
    admin = User(organization_id=org.organization_id, email=email,
                 password_hash=hash_password(temp_pw), role="hr",
                 name=name, phone=phone, status="active")
    db.add(admin)
    db.commit()
    db.refresh(org)
    audit(db, "telegram-bot", "customer.registered", str(org.organization_id),
          company, organization_id=org.organization_id)
    return {"ok": True, "organization_id": org.organization_id,
            "company": org.name, "email": email, "temp_password": temp_pw,
            "message": "Account created. You can sign in to the portal with this "
                       "email and temporary password."}


@router.get("/search")
def search(q: str = "", db: Session = Depends(get_db),
           x_bot_token: str = Header(default="")):
    """Find existing customers by company name, person name, or email."""
    _require_bot(x_bot_token)
    q = (q or "").strip()[:120]
    if not q:
        return []
    like = f"%{q}%"
    # orgs whose company matches, OR that have a user whose name/email matches
    org_ids = {o.organization_id for o in
               db.query(Organization).filter(Organization.name.ilike(like)).all()}
    for u in db.query(User).filter(
            or_(User.name.ilike(like), User.email.ilike(like))).all():
        if u.organization_id:
            org_ids.add(u.organization_id)

    results = []
    for oid in sorted(org_ids):
        org = db.get(Organization, oid)
        if not org:
            continue
        admin = (db.query(User)
                 .filter(User.organization_id == oid, User.role == "hr")
                 .order_by(User.user_id).first())
        results.append({
            "organization_id": oid,
            "company": org.name,
            "contact_name": admin.name if admin else "",
            "email": admin.email if admin else "",
            "plan": org.plan,
            "status": org.status,
            "expiry": _active_expiry(db, oid),
        })
    return results