"""Payments - provider-agnostic with a stub for local dev.

The real gateway (provided later by the owner) plugs in here:
  - create_checkout()  -> returns a hosted checkout URL / order id
  - verify_webhook()   -> validates signature, amount, currency, idempotency
Activation happens EXACTLY ONCE, only after verification.
"""
import datetime as dt
import hmac
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, current_user, tenant_org
from ..models import Organization, Payment, User
from ..schemas import CheckoutIn, CheckoutOut, PaymentOut
from . import subscriptions

router = APIRouter(prefix="/api/payments", tags=["payments"])


def create_checkout(db: Session, org_id: int, plan: str, seats: int) -> CheckoutOut:
    """Provider hook. Stub returns a fake order; swap for Razorpay/Stripe/custom."""
    q = subscriptions.PRICING.get(plan, subscriptions.PRICING["monthly"])
    amount = round(q["unit_price"] * max(1, seats), 2)
    order_id = f"order_{uuid.uuid4().hex[:16]}"
    prov = settings.payment_provider
    pay = Payment(organization_id=org_id, provider=prov, reference=order_id,
                  order_id=order_id, amount=amount, status="pending",
                  seats=seats, plan=plan)
    db.add(pay)
    db.commit()
    checkout_url = "" if prov == "stub" else f"https://checkout.example/{order_id}"
    return CheckoutOut(order_id=order_id, amount=amount, currency="INR",
                       provider=prov, checkout_url=checkout_url)


def _verify_signature(raw: bytes, signature: str) -> bool:
    """Constant-time webhook signature check (provider secret). Stub = always true
    when no secret configured; real providers override with HMAC of the body."""
    secret = settings.payment_webhook_secret
    if not secret:
        return True
    expected = hmac.new(secret.encode(), raw, "sha256").hexdigest()
    return hmac.compare_digest(expected, signature or "")


@router.post("/checkout", response_model=CheckoutOut)
def checkout(body: CheckoutIn, db: Session = Depends(get_db),
             user: User = Depends(current_user)):
    org = tenant_org(user)
    return create_checkout(db, org, body.plan, body.seats)


@router.get("/history", response_model=list[PaymentOut])
def history(db: Session = Depends(get_db), user: User = Depends(current_user)):
    org = tenant_org(user)
    return db.query(Payment).filter(Payment.organization_id == org)\
        .order_by(Payment.payment_id.desc()).all()


@router.post("/webhook")
async def webhook(request: Request, db: Session = Depends(get_db),
                  x_signature: str = Header(default="")):
    """Signed provider webhook -> verify -> activate subscription exactly once."""
    raw = await request.body()
    if not _verify_signature(raw, x_signature):
        raise HTTPException(status_code=401, detail="invalid signature")
    data = await request.json()
    order_id = str(data.get("order_id", ""))
    status = str(data.get("status", "")).lower()
    pay = db.query(Payment).filter(Payment.order_id == order_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="unknown order")
    # idempotency: only the first paid transition activates
    if pay.status == "paid":
        return {"ok": True, "already_processed": True}
    if status in ("paid", "success"):
        pay.status = "paid"
        pay.verified_at = dt.datetime.now(dt.timezone.utc)
        db.add(pay)
        db.commit()
        subscriptions.activate(db, pay.organization_id, pay.plan or "monthly",
                               pay.seats or 1)
        audit(db, "payment-worker", "payment.paid", order_id,
              organization_id=pay.organization_id)
        return {"ok": True, "activated": True}
    pay.status = "failed" if status == "failed" else pay.status
    db.add(pay)
    db.commit()
    return {"ok": True, "status": pay.status}