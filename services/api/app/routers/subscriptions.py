"""Subscription quotes and lifecycle (activation happens after verified payment)."""
import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user, tenant_org
from ..models import Organization, Subscription, User
from ..schemas import QuoteIn, QuoteOut

router = APIRouter(prefix="/api/subscriptions", tags=["subscriptions"])

# Configurable pricing (do not hardcode as final - owner confirms the price list).
PRICING = {
    "monthly": {"unit_price": 125.0, "term_days": 31},
    "annual": {"unit_price": 1375.0, "term_days": 365},   # ~10 months price
}


@router.post("/quote", response_model=QuoteOut)
def quote(body: QuoteIn, user: User = Depends(current_user)):
    if body.plan not in PRICING:
        raise HTTPException(status_code=400, detail="plan must be monthly|annual")
    p = PRICING[body.plan]
    seats = max(1, int(body.seats))
    amount = round(p["unit_price"] * seats, 2)
    return QuoteOut(plan=body.plan, seats=seats, unit_price=p["unit_price"],
                    amount=amount, term_days=p["term_days"])


@router.get("/current")
def current(db: Session = Depends(get_db), user: User = Depends(current_user)):
    org = tenant_org(user)
    sub = db.query(Subscription).filter(Subscription.organization_id == org)\
        .order_by(Subscription.subscription_id.desc()).first()
    if not sub:
        return {"subscription": None}
    return {"subscription": {
        "plan": sub.plan, "seats": sub.seats, "start": sub.start,
        "end": sub.end, "status": sub.status, "entitlement_id": sub.entitlement_id}}


def activate(db: Session, org_id: int, plan: str, seats: int) -> Subscription:
    """Idempotent activation - called only after a verified payment."""
    p = PRICING.get(plan, PRICING["monthly"])
    now = dt.datetime.now(dt.timezone.utc)
    existing = db.query(Subscription).filter(Subscription.organization_id == org_id,
                                             Subscription.status == "active").first()
    start = now
    if existing and existing.end:
        end = existing.end
        if end.tzinfo is None:                     # DB may return naive datetimes
            end = end.replace(tzinfo=dt.timezone.utc)
        if end > now:
            start = end                            # renew: extend from current end
        db.delete(existing)
    sub = Subscription(
        organization_id=org_id, plan=plan, seats=seats, start=start,
        end=start + dt.timedelta(days=p["term_days"]), status="active",
        entitlement_id=f"WP-{org_id}-{now.strftime('%Y%m%d%H%M%S')}")
    org = db.get(Organization, org_id)
    if org:
        org.plan = plan
        org.seat_limit = seats
        db.add(org)
    db.add(sub)
    db.commit()
    return sub