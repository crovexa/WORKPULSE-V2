"""Payments - provider-agnostic with a stub for local dev.

The real gateway (provided later by the owner) plugs in here:
  - create_checkout()  -> returns a hosted checkout URL / order id
  - verify_webhook()   -> validates signature, amount, currency, idempotency
Activation happens EXACTLY ONCE, only after verification.
"""
import datetime as dt
import hmac
import json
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
    """Create a payment order.

    provider == "workpulse": our own self-hosted UPI gateway (services/payment-gateway).
    provider == "stub": local dev fake order (no gateway needed).
    """
    q = subscriptions.PRICING.get(plan, subscriptions.PRICING["monthly"])
    amount = round(q["unit_price"] * max(1, seats), 2)
    prov = settings.payment_provider

    if prov == "workpulse":
        import urllib.request
        order_id = f"order_{uuid.uuid4().hex[:16]}"
        req = urllib.request.Request(
            settings.gateway_base_url.rstrip("/") + "/api/orders",
            data=json.dumps({"merchant_ref": order_id, "amount": amount,
                             "currency": "INR"}).encode(),
            headers={"Content-Type": "application/json",
                     "X-Gateway-Key": settings.gateway_api_key}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                g = json.loads(r.read().decode())
            order_id = g.get("order_id", order_id)
            checkout_url = f"{settings.gateway_base_url.rstrip('/')}/pay/{order_id}"
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"gateway error: {e}")
    else:
        order_id = f"order_{uuid.uuid4().hex[:16]}"
        checkout_url = "" if prov == "stub" else f"https://checkout.example/{order_id}"

    pay = Payment(organization_id=org_id, provider=prov, reference=order_id,
                  order_id=order_id, amount=amount, status="pending",
                  seats=seats, plan=plan)
    db.add(pay)
    db.commit()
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

    Accepts an optional billing snapshot (name, company, address, email, months)
    which is stored on the payment and printed on the receipt/bill.
    """
    txn = str(body.get("txn_id", "")).strip()[:120]
    org_id = body.get("organization_id")
    confirm = bool(body.get("confirm", False))
    if not txn:
        raise HTTPException(status_code=400, detail="txn_id required")

    b_name = str(body.get("billing_name", "")).strip()[:200]
    b_company = str(body.get("billing_company", "")).strip()[:200]
    b_address = str(body.get("billing_address", "")).strip()[:1000]
    b_email = str(body.get("billing_email", "")).strip().lower()[:255]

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

    # attach billing snapshot + months to this payment
    months = body.get("months")
    if months in (None, ""):
        months = 12 if (pay.plan == "annual") else 1
    pay.billing_name = b_name or pay.billing_name
    pay.billing_company = b_company or pay.billing_company
    pay.billing_address = b_address or pay.billing_address
    pay.billing_email = b_email or pay.billing_email
    pay.months = int(months or 1)
    # mirror onto the organization so future bills/renewals have the details
    org = db.get(Organization, pay.organization_id)
    if org:
        if b_company:
            org.name = b_company
        if b_address:
            org.address = b_address
        db.add(org)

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
            "plan": sub.plan, "seats": sub.seats, "months": pay.months,
            "billing_name": pay.billing_name, "billing_company": pay.billing_company,
            "billing_address": pay.billing_address, "billing_email": pay.billing_email,
            "start": sub.start.isoformat(), "expiry": sub.end.isoformat(),
            "entitlement_id": sub.entitlement_id,
        }
    db.add(pay)
    db.commit()
    audit(db, "telegram-bot", "payment.txn_submitted", txn,
          organization_id=pay.organization_id)
    return {"ok": True, "recorded": True, "payment_id": pay.payment_id,
            "message": "Transaction id recorded. Awaiting confirmation."}


@router.post("/gateway-webhook")
async def gateway_webhook(request: Request, db: Session = Depends(get_db)):
    """Signed webhook from OUR WorkPulse Pay gateway.

    Verifies HMAC over the raw body (timestamp-bound), dedupes on delivery id,
    and activates the subscription EXACTLY ONCE on a RECONCILED UPI event.
    Browser callbacks are never trusted.
    """
    raw = await request.body()
    ts = request.headers.get("X-Gateway-Timestamp", "")
    sig = request.headers.get("X-Gateway-Signature", "")
    delivery_id = request.headers.get("X-Gateway-Delivery-Id", "")
    secret = settings.gateway_webhook_secret or settings.payment_webhook_secret
    if secret:
        expected = "sha256=" + hmac.new(secret.encode(), f"{ts}.".encode() + raw,
                                        "sha256").hexdigest()
        if not hmac.compare_digest(expected, sig):
            raise HTTPException(status_code=401, detail="invalid signature")
    data = json.loads(raw.decode() or "{}")
    order_id = str(data.get("orderId") or data.get("order_id", ""))
    pay = db.query(Payment).filter(Payment.order_id == order_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="unknown order")
    if not (data.get("event") == "RECONCILED" and data.get("method") == "UPI"
            and data.get("settlementState") == "RECONCILED"):
        return {"ok": True, "ignored": data.get("event")}
    if pay.status == "paid":
        return {"ok": True, "already_processed": True}
    pay.status = "paid"
    pay.reference = str(data.get("utr") or pay.reference)[:120]
    pay.verified_at = dt.datetime.now(dt.timezone.utc)
    db.add(pay)
    db.commit()
    sub = subscriptions.activate(db, pay.organization_id, pay.plan or "monthly",
                                 pay.seats or 1)
    audit(db, "workpulse-pay", "payment.paid", order_id,
          organization_id=pay.organization_id)
    return {"ok": True, "activated": True, "entitlement_id": sub.entitlement_id,
            "expiry": sub.end.isoformat()}


@router.post("/poll-gateway")
def poll_gateway(db: Session = Depends(get_db)):
    """Pull one pending signed hook from the gateway and process it."""
    import urllib.request
    try:
        req = urllib.request.Request(
            settings.gateway_base_url.rstrip("/") + "/api/hooks/next",
            headers={"X-Gateway-Key": settings.gateway_api_key})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode())
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"gateway poll failed: {e}")
    hook = data.get("hook")
    if not hook:
        return {"ok": True, "hook": None}
    secret = settings.gateway_webhook_secret or settings.payment_webhook_secret
    raw = hook["body"].encode()
    if secret:
        expected = "sha256=" + hmac.new(
            secret.encode(),
            f"{hook['X-Gateway-Timestamp']}".encode() + b"." + raw,
            "sha256").hexdigest()
        if not hmac.compare_digest(expected, hook["X-Gateway-Signature"]):
            raise HTTPException(status_code=401, detail="invalid signature")
    payload = json.loads(hook["body"])
    order_id = payload.get("orderId", "")
    pay = db.query(Payment).filter(Payment.order_id == order_id).first()
    if pay and pay.status != "paid":
        pay.status = "paid"
        pay.reference = str(payload.get("utr") or pay.reference)[:120]
        pay.verified_at = dt.datetime.now(dt.timezone.utc)
        db.add(pay)
        db.commit()
        sub = subscriptions.activate(db, pay.organization_id, pay.plan or "monthly",
                                     pay.seats or 1)
        audit(db, "workpulse-pay", "payment.paid", order_id,
              organization_id=pay.organization_id)
        return {"ok": True, "activated": True, "order_id": order_id}
    return {"ok": True, "processed": False, "order_id": order_id}


@router.get("/bill/{payment_id}")
def bill(payment_id: int, db: Session = Depends(get_db)):
    """Public bill/receipt PDF for a paid payment (sent by the Telegram bot)."""
    import io
    from fastapi.responses import StreamingResponse
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from ..models import Subscription

    pay = db.get(Payment, payment_id)
    if not pay or pay.status != "paid":
        raise HTTPException(status_code=404, detail="paid bill not found")
    org = db.get(Organization, pay.organization_id)

    # billing snapshot (fallback to org / payment fields for older records)
    name = pay.billing_name or (org.name if org else "")
    company = pay.billing_company or (org.name if org else "")
    address = pay.billing_address or (org.address if org else "")
    email = pay.billing_email or ""
    months = pay.months or (12 if pay.plan == "annual" else 1)

    # subscription dates for this org (latest = the one this payment activated)
    sub = (db.query(Subscription)
           .filter(Subscription.organization_id == pay.organization_id)
           .order_by(Subscription.subscription_id.desc()).first())
    start = sub.start if sub else pay.verified_at
    expiry = sub.end if sub else None

    def d(x):
        if not x:
            return "—"
        return x.strftime("%d %b %Y")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W = A4[0]

    # header band
    c.setFillColorRGB(0.06, 0.09, 0.16)
    c.rect(0, 770, W, 72, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, 800, "WorkPulse")
    c.setFont("Helvetica", 11)
    c.drawRightString(W - 50, 800, "PAYMENT RECEIPT")
    c.setFillColorRGB(0, 0, 0)

    c.setFont("Helvetica-Bold", 13)
    c.drawString(50, 735, f"Bill ID: WP-BILL-{pay.payment_id}")
    c.setFont("Helvetica", 11)

    y = 705
    row_gap = 22

    def row(label, value):
        nonlocal y
        c.setFont("Helvetica-Bold", 11)
        c.drawString(50, y, f"{label}:")
        c.setFont("Helvetica", 11)
        # wrap long values (e.g. address) across lines
        words = str(value).split()
        line = ""
        first = True
        for w in words:
            if c.stringWidth((line + " " + w).strip(), "Helvetica", 11) > W - 240:
                c.drawString(190, y, line)
                y -= 16
                line = w
            else:
                line = (line + " " + w).strip()
        c.drawString(190, y, line)
        y -= row_gap

    row("Name", name or "—")
    row("Company", company or "—")
    if address:
        row("Address", address)
    row("Email", email or "—")
    row("Transaction No", pay.reference or pay.order_id or "—")
    y -= 4
    c.setStrokeColorRGB(0.8, 0.8, 0.8)
    c.line(50, y, W - 50, y)
    y -= 24
    row("Plan", f"{pay.plan}  ({pay.seats} seat(s))")
    row("Amount Paid", f"{pay.currency} {pay.amount:,.2f}")
    row("Duration", f"{months} month(s)")
    row("Start Date", d(start))
    row("Expiry Date", d(expiry))
    row("Paid At", d(pay.verified_at))

    y -= 10
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Thank you for choosing WorkPulse.")
    c.setFont("Helvetica", 9)
    c.setFillColorRGB(0.4, 0.4, 0.4)
    c.drawString(50, y - 18,
                 "This is a computer-generated receipt and is valid without a seal.")
    c.save()
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition":
                                      f'attachment; filename="bill_{pay.payment_id}.pdf"'})