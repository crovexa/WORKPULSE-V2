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


@router.post("/verify-txn")
def verify_txn(body: dict, db: Session = Depends(get_db)):
    """Manual verification (Telegram QR flow): the customer submits the bank/QR
    transaction id (UTR/reference). The holder later confirms it in the portal.

    For the QR flow there is no signed gateway webhook, so activation happens
    after the transaction id is recorded and confirmed. This endpoint records the
    txn id against the latest pending order of the organization and, when
    `confirm` is true (holder/admin action), activates exactly once.
    """
    txn = str(body.get("txn_id", "")).strip()[:120]
    org_id = body.get("organization_id")
    confirm = bool(body.get("confirm", False))
    if not txn:
        raise HTTPException(status_code=400, detail="txn_id required")

    # find the most recent pending payment (optionally scoped to an org)
    q = db.query(Payment).filter(Payment.status == "pending")
    if org_id:
        q = q.filter(Payment.organization_id == int(org_id))
    pay = q.order_by(Payment.payment_id.desc()).first()
    if not pay:
        # QR/Telegram flow: no authenticated checkout happened, so create a
        # pending order from the supplied plan/seats (first org by default).
        from ..models import Organization
        if not org_id:
            org = db.query(Organization).order_by(Organization.organization_id).first()
            if not org:
                raise HTTPException(status_code=400, detail="no organization exists")
            org_id = org.organization_id
        plan = str(body.get("plan", "monthly"))[:20]
        seats = max(1, int(body.get("seats", 1) or 1))
        q2 = subscriptions.PRICING.get(plan, subscriptions.PRICING["monthly"])
        pay = Payment(organization_id=int(org_id), provider="qr",
                      reference="", order_id=f"order_{uuid.uuid4().hex[:16]}",
                      amount=round(q2["unit_price"] * seats, 2), status="pending",
                      seats=seats, plan=plan)
        db.add(pay)
        db.flush()

    pay.reference = txn                              # store the UTR/transaction id
    if confirm:
        if pay.status == "paid":
            return {"ok": True, "already_processed": True, "payment_id": pay.payment_id}
        pay.status = "paid"
        pay.verified_at = dt.datetime.now(dt.timezone.utc)
        db.add(pay)
        db.commit()
        sub = subscriptions.activate(db, pay.organization_id, pay.plan or "monthly",
                                     pay.seats or 1)
        audit(db, "holder", "payment.verified", txn, organization_id=pay.organization_id)
        return {
            "ok": True, "activated": True, "payment_id": pay.payment_id,
            "amount": pay.amount, "currency": pay.currency, "txn_id": txn,
            "plan": sub.plan, "seats": sub.seats,
            "expiry": sub.end.isoformat(), "entitlement_id": sub.entitlement_id,
        }
    db.add(pay)
    db.commit()
    audit(db, "telegram-bot", "payment.txn_submitted", txn,
          organization_id=pay.organization_id)
    return {"ok": True, "recorded": True, "payment_id": pay.payment_id,
            "message": "Transaction id recorded. Awaiting confirmation."}


@router.get("/bill/{payment_id}")
def bill(payment_id: int, db: Session = Depends(get_db)):
    """Public bill/receipt PDF for a paid payment (sent by the Telegram bot)."""
    import io
    from fastapi.responses import StreamingResponse
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    pay = db.get(Payment, payment_id)
    if not pay or pay.status != "paid":
        raise HTTPException(status_code=404, detail="paid bill not found")
    org = db.get(Organization, pay.organization_id)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, 790, "WorkPulse - Payment Receipt")
    c.setFont("Helvetica", 11)
    lines = [
        f"Bill ID     : WP-BILL-{pay.payment_id}",
        f"Organization: {org.name if org else pay.organization_id}",
        f"Plan        : {pay.plan}",
        f"Seats       : {pay.seats}",
        f"Amount      : {pay.currency} {pay.amount}",
        f"Provider    : {pay.provider}",
        f"Reference   : {pay.reference}",
        f"Paid at     : {pay.verified_at}",
    ]
    y = 750
    for ln in lines:
        c.drawString(50, y, ln)
        y -= 20
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y - 20, "Thank you for choosing WorkPulse.")
    c.save()
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition":
                                      f'attachment; filename="bill_{pay.payment_id}.pdf"'})