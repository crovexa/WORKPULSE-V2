r"""WorkPulse Pay - our own self-hosted UPI payment gateway.

Inspired by the YouPI-PG architecture but written from scratch for WorkPulse:

  - Orders with integer-paise amounts (no float drift)
  - Dynamic UPI QR (upi:// URI) generated per order
  - Single-slot FIFO queue (one active payer at a time -> no amount ambiguity)
  - HMAC-SHA256 signed webhooks (raw-body signature, timestamp-bound, delivery id)
  - Manual "confirm" endpoint (operator/holder verifies the bank UTR) because we
    do NOT ship a bank SMS/Gmail observer yet. This is the safe, honest default:
    activation only happens on an explicit confirmed payment.
  - SQLite (WAL) storage, zero external services

Run:
  pip install fastapi uvicorn qrcode
  python -m uvicorn app:app --port 6200     (from this folder)

Config via env (.env supported):
  GATEWAY_UPI_ID       receiving UPI address (e.g. yourname@okhdfcbank)
  GATEWAY_PAYEE_NAME   name shown in the payer's UPI app
  GATEWAY_WEBHOOK_SECRET  HMAC secret for signed webhooks
  GATEWAY_API_KEY      key the WorkPulse backend must send (X-Gateway-Key)
  GATEWAY_DB           sqlite path (default ./gateway.db)
"""
import datetime as dt
import hashlib
import hmac
import json
import os
import sqlite3
import threading
import time
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

UPI_ID = os.environ.get("GATEWAY_UPI_ID", "workpulse@upi")
PAYEE_NAME = os.environ.get("GATEWAY_PAYEE_NAME", "WorkPulse")
WEBHOOK_SECRET = os.environ.get("GATEWAY_WEBHOOK_SECRET", "change-me-webhook-secret")
API_KEY = os.environ.get("GATEWAY_API_KEY", "change-me-api-key")
DB_PATH = os.environ.get("GATEWAY_DB", os.path.join(os.path.dirname(__file__), "gateway.db"))
BASE_PUBLIC = os.environ.get("GATEWAY_PUBLIC_URL", "http://127.0.0.1:6200")

app = FastAPI(title="WorkPulse Pay Gateway", version="1.0")
_lock = threading.Lock()


# --------------------------------------------------------------------------- db
def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL;")
    con.execute("PRAGMA foreign_keys=ON;")
    return con


def init_db():
    with db() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id     TEXT PRIMARY KEY,
                merchant_ref TEXT,
                amount_paise INTEGER NOT NULL,
                currency     TEXT DEFAULT 'INR',
                status       TEXT DEFAULT 'pending',  -- pending|active|paid|failed|cancelled|expired
                utr          TEXT,
                method       TEXT,
                created_at   INTEGER,
                paid_at      INTEGER,
                webhook_secret TEXT
            );
            CREATE TABLE IF NOT EXISTS queue (
                seq         INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id    TEXT,
                enqueued_at INTEGER
            );
            CREATE TABLE IF NOT EXISTS deliveries (
                delivery_id TEXT PRIMARY KEY,
                order_id    TEXT,
                event       TEXT,
                created_at  INTEGER
            );
            """
        )


init_db()


# --------------------------------------------------------------------------- helpers
def now_ms() -> int:
    return int(time.time() * 1000)


def sign(secret: str, ts: int, raw: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), f"{ts}.".encode() + raw,
                                hashlib.sha256).hexdigest()


def upi_uri(order: sqlite3.Row) -> str:
    amt = f"{order['amount_paise'] / 100:.2f}"
    # UPI deep link; tr=merchant order ref so the payer's app shows it
    return (f"upi://pay?pa={UPI_ID}&pn={PAYEE_NAME}&am={amt}"
            f"&cu={order['currency']}&tn=WorkPulse%20subscription&tr={order['order_id']}")


def qr_png_bytes(text: str) -> bytes:
    import io
    import qrcode
    img = qrcode.make(text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def enqueue(order_id: str):
    with db() as con:
        con.execute("INSERT INTO queue(order_id, enqueued_at) VALUES(?,?)",
                    (order_id, now_ms()))


def active_order():
    with db() as con:
        row = con.execute("SELECT * FROM orders WHERE status='active' "
                          "ORDER BY created_at LIMIT 1").fetchone()
    return row


def promote_next():
    """If no active order, promote the oldest pending from the queue."""
    if active_order():
        return
    with db() as con:
        nxt = con.execute("SELECT order_id FROM queue WHERE order_id IN "
                          "(SELECT order_id FROM orders WHERE status='pending') "
                          "ORDER BY seq LIMIT 1").fetchone()
        if nxt:
            con.execute("UPDATE orders SET status='active' WHERE order_id=?",
                        (nxt["order_id"],))


# --------------------------------------------------------------------------- auth
def require_key(x_gateway_key: str = Header(default="")):
    if not hmac.compare_digest(x_gateway_key or "", API_KEY):
        raise HTTPException(status_code=401, detail="invalid gateway key")


# --------------------------------------------------------------------------- models
class OrderIn(BaseModel):
    merchant_ref: str = ""
    amount: float          # rupees; converted to paise
    currency: str = "INR"


class ConfirmIn(BaseModel):
    utr: str
    order_id: str


# --------------------------------------------------------------------------- API
@app.get("/healthz")
def healthz():
    return {"ok": True, "service": "workpulse-pay", "upi_id": UPI_ID}


@app.post("/api/orders")
def create_order(body: OrderIn, _: str = Depends(require_key)):
    paise = int(round(body.amount * 100))
    if paise <= 0:
        raise HTTPException(status_code=400, detail="amount must be > 0")
    order_id = f"WP-{uuid.uuid4().hex[:16]}"
    ts = now_ms()
    with db() as con:
        con.execute(
            "INSERT INTO orders(order_id, merchant_ref, amount_paise, currency, "
            "status, created_at, webhook_secret) VALUES(?,?,?,?,'pending',?,?)",
            (order_id, body.merchant_ref[:120], paise, body.currency, ts, WEBHOOK_SECRET))
    enqueue(order_id)
    promote_next()
    row = db().execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    return {
        "order_id": order_id,
        "amount": body.amount,
        "amount_paise": paise,
        "currency": body.currency,
        "status": row["status"],
        "upi_uri": upi_uri(row),
        "payee": PAYEE_NAME,
        "vpa": UPI_ID,
    }


@app.get("/api/orders/{order_id}")
def get_order(order_id: str, _: str = Depends(require_key)):
    row = db().execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="unknown order")
    return {
        "order_id": row["order_id"], "amount_paise": row["amount_paise"],
        "amount": row["amount_paise"] / 100, "currency": row["currency"],
        "status": row["status"], "utr": row["utr"],
        "upi_uri": upi_uri(row),
    }


@app.get("/api/queue")
def queue_state(_: str = Depends(require_key)):
    with db() as con:
        rows = con.execute("SELECT q.order_id, q.seq, o.status FROM queue q "
                           "JOIN orders o ON o.order_id=q.order_id "
                           "ORDER BY q.seq").fetchall()
    return {"active": (active_order() or {}) and active_order()["order_id"],
            "waiting": [r["order_id"] for r in rows if r["status"] == "pending"]}


@app.post("/api/confirm")
def confirm(body: ConfirmIn, _: str = Depends(require_key)):
    """Operator confirms a real bank payment by UTR -> mark paid + fire webhook.

    This is the manual, honest confirmation path (no bank observer yet). The
    WorkPulse backend only activates a subscription after the signed webhook.
    """
    row = db().execute("SELECT * FROM orders WHERE order_id=?", (body.order_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="unknown order")
    if row["status"] == "paid":
        return {"ok": True, "already_paid": True}
    utr = body.utr.strip()[:40]
    if not utr:
        raise HTTPException(status_code=400, detail="utr required")
    with db() as con:
        con.execute("UPDATE orders SET status='paid', utr=?, method='UPI', "
                    "paid_at=? WHERE order_id=?", (utr, now_ms(), body.order_id))
        con.execute("DELETE FROM queue WHERE order_id=?", (body.order_id,))
    promote_next()
    _deliver(row, utr)
    return {"ok": True, "order_id": body.order_id, "status": "paid"}


def _deliver(order: sqlite3.Row, utr: str):
    """Queue a signed webhook delivery record (the backend polls or receives it).

    We store the delivery so a separate pusher (or the backend's poll) can send
    it reliably with retries. Signature is computed over the exact body bytes.
    """
    delivery_id = str(uuid.uuid4())
    ts = now_ms()
    payload = {
        "event": "RECONCILED",
        "method": "UPI",
        "settlementState": "RECONCILED",
        "orderId": order["order_id"],
        "merchantRef": order["merchant_ref"],
        "amount": f"{order['amount_paise'] / 100:.2f}",
        "amountPaise": order["amount_paise"],
        "currency": order["currency"],
        "utr": utr,
        "deliveryId": delivery_id,
        "timestamp": ts,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode()
    sig = sign(WEBHOOK_SECRET, ts, raw)
    sig_v2 = "sha256=" + hmac.new(WEBHOOK_SECRET.encode(),
                                  f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    with db() as con:
        con.execute("INSERT OR IGNORE INTO deliveries(delivery_id, order_id, event, "
                    "created_at) VALUES(?,?,?,?)",
                    (delivery_id, order["order_id"], "RECONCILED", ts))
    _pending_hooks.append({"url": None, "raw": raw, "sig": sig, "sig_v2": sig_v2,
                           "delivery_id": delivery_id, "ts": ts,
                           "order_id": order["order_id"]})


# In-memory outbound hook queue (a real deploy would persist + worker this).
_pending_hooks: list[dict] = []
_HOOK_LOCK = threading.Lock()


@app.get("/api/hooks/next")
def hooks_next(_: str = Depends(require_key)):
    """Backend long-poll: fetch the next signed webhook payload + headers."""
    with _HOOK_LOCK:
        if not _pending_hooks:
            return JSONResponse({"hook": None})
        h = _pending_hooks.pop(0)
    return {"hook": {
        "body": h["raw"].decode(),
        "X-Gateway-Signature": h["sig"],
        "X-Gateway-Signature-V2": h["sig_v2"],
        "X-Gateway-Delivery-Id": h["delivery_id"],
        "X-Gateway-Timestamp": str(h["ts"]),
        "order_id": h["order_id"],
    }}


# --------------------------------------------------------------------------- checkout page
@app.get("/pay/{order_id}", response_class=HTMLResponse)
def pay_page(order_id: str):
    row = db().execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    if not row:
        return HTMLResponse("<h3>Unknown order</h3>", status_code=404)
    uri = upi_uri(row)
    png = qr_png_bytes(uri)
    import base64
    b64 = base64.b64encode(png).decode()
    paid = row["status"] == "paid"
    html = f"""<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>WorkPulse Pay</title>
<style>
body{{font-family:system-ui;background:#0b1020;color:#e7ecff;margin:0;
display:flex;min-height:100vh;align-items:center;justify-content:center}}
.card{{background:#141a33;padding:32px;border-radius:18px;text-align:center;
box-shadow:0 10px 40px #0008;max-width:360px}}
img{{background:#fff;border-radius:12px;padding:10px;width:240px;height:240px}}
.amt{{font-size:30px;font-weight:800;margin:8px 0}}
.upi{{color:#8ab4ff;word-break:break-all;font-size:13px}}
a{{display:inline-block;margin-top:14px;background:#3b82f6;color:#fff;
padding:12px 18px;border-radius:12px;text-decoration:none;font-weight:600}}
</style></head><body><div class=card>
<h2>WorkPulse Pay</h2>
<div class=amt>&#8377;{row['amount_paise']/100:.2f}</div>
<p>Scan with any UPI app to pay <b>{PAYEE_NAME}</b></p>
<img src="data:image/png;base64,{b64}" alt="UPI QR">
<p class=upi>Order {order_id}<br>UPI: {UPI_ID}</p>
{"<h3 style=color:#4ade80>PAYMENT CONFIRMED</h3>" if paid else
 '<a href="upi:'+uri+'">Open UPI app</a>'}
</div></body></html>"""
    return HTMLResponse(html)


def run():
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("GATEWAY_PORT", "6200")))


if __name__ == "__main__":
    run()