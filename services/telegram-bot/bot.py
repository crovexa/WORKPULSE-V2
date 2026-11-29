"""WorkPulse Telegram purchase bot (V2).

Flow:
  /start -> new purchaser OR existing customer?
    NEW      -> name -> company -> address -> email -> plan -> seats -> quote
                -> confirm -> PAYMENT QR -> send UTR -> instant rich bill + kit
    EXISTING -> send company / person / email -> bot finds the account
                (if several match, asks for email) -> renew (plan + seats) ->
                PAYMENT QR -> UTR -> instant rich bill

The bill PDF contains: name, company, address, transaction number, email,
amount paid, duration (months), start date and expiry date.

Uses python-telegram-bot if TELEGRAM_BOT_TOKEN is set, otherwise a DRY-RUN
console mode for testing. No card details/passwords are collected in chat.
Tokens stay in the backend/bot env.
"""
import os
import json
import urllib.request
import urllib.parse
import urllib.error

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
BOT_SERVICE_TOKEN = os.environ.get("BOT_SERVICE_TOKEN", "change-me-bot-token")
QR_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "payment_qr.jpg")
KIT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workpulse_kit.zip")

PLANS = {
    "monthly": {"label": "Monthly", "unit_price": 125.0, "term_days": 31, "months": 1},
    "annual": {"label": "Annual", "unit_price": 1375.0, "term_days": 365, "months": 12},
}

HELP = (
    "WorkPulse plans:\n"
    "/plans - show monthly & annual plans\n"
    "/monthly - choose monthly\n"
    "/annual - choose annual\n"
    "/status - your subscription status\n"
    "/renew - renew an existing subscription\n"
    "/new - start a new purchase\n"
    "/support - support link\n"
    "New here? Type /new. Already a customer? Type /renew."
)


def quote(plan: str, seats: int) -> str:
    p = PLANS.get(plan, PLANS["monthly"])
    amount = round(p["unit_price"] * max(1, seats), 2)
    return (f"{p['label']} plan for {seats} employee(s): "
            f"₹{amount} for {p['months']} month(s).")


# per-chat state
STATE: dict[int, dict] = {}


def _api(method: str, path: str, obj: dict | None = None,
         bot: bool = False) -> dict:
    headers = {"Content-Type": "application/json"}
    if bot:
        headers["X-Bot-Token"] = BOT_SERVICE_TOKEN
    data = json.dumps(obj).encode() if obj is not None else None
    req = urllib.request.Request(API_BASE + path, data=data, method=method,
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def _find_customers(q: str) -> list:
    try:
        return _api("GET", f"/api/customers/search?q={urllib.parse.quote(q)}",
                    bot=True)
    except Exception:
        return []


def _register(body: dict) -> dict:
    return _api("POST", "/api/customers/register", body, bot=True)


def respond(chat_id: int, text: str) -> tuple[str, str]:
    """Return (reply_text, action).

    action: '' (plain) | 'qr' (also send the payment QR photo) | 'bill'
    (also send the receipt PDF + kit). Pure + testable without Telegram.
    """
    raw = (text or "").strip()
    t = raw.lower()
    st = STATE.setdefault(chat_id, {})
    stage = st.get("stage", "")

    # ---- new-purchaser detail collection ----
    if stage == "new_name" and not t.startswith("/"):
        st["name"] = raw[:200]
        st["stage"] = "new_company"
        return ("Thanks. What is your company / organization name?", "")
    if stage == "new_company" and not t.startswith("/"):
        st["company"] = raw[:200]
        st["stage"] = "new_address"
        return ("What is the billing address? (or type 'skip')", "")
    if stage == "new_address" and not t.startswith("/"):
        st["address"] = "" if t == "skip" else raw[:1000]
        st["stage"] = "new_email"
        return ("What is your email address? (used for sign-in and the bill)", "")
    if stage == "new_email" and not t.startswith("/"):
        st["email"] = raw.lower()[:255]
        try:
            res = _register({"name": st.get("name", ""),
                             "company": st.get("company", ""),
                             "address": st.get("address", ""),
                             "email": st.get("email", ""),
                             "phone": st.get("phone", "")})
        except urllib.error.HTTPError as e:
            detail = "could not create account"
            try:
                detail = json.loads(e.read().decode()).get("detail", detail)
            except Exception:
                pass
            st["stage"] = "new_email"
            return (f"Could not create your account: {detail}\n\n"
                    "Please send your email again, or /start to retry.", "")
        except Exception as e:
            st["stage"] = "new_email"
            return (f"Server not reachable ({e}). Send your email again to retry.", "")
        st["org_id"] = res.get("organization_id")
        st["temp_pw"] = res.get("temp_password", "")
        return ("✅ Account created!\n"
                f"Company: {st.get('company')}\n"
                f"Your sign-in email: {st.get('email')}\n"
                f"Temporary password: {st['temp_pw']}\n"
                f"(org id: {st.get('org_id')})\n\n"
                "Send /monthly or /annual, then tell me how many employees.", "")

    # ---- existing-customer lookup ----
    if stage == "find_existing" and not t.startswith("/"):
        matches = _find_customers(raw)
        st["matches"] = matches
        if not matches:
            st["stage"] = ""
            return ("No account found for that. Type /new to buy, or try a "
                    "different name/email.", "")
        if len(matches) == 1:
            m = matches[0]
            st["org_id"] = m["organization_id"]
            st["company"] = m.get("company", "")
            st["email"] = m.get("email", "")
            st["name"] = m.get("contact_name", "")
            st["stage"] = ""
            exp = (m.get("expiry") or "")[:10]
            return (f"Found: {m.get('company')} (org {m['organization_id']})\n"
                    f"Contact: {m.get('contact_name')} · {m.get('email')}\n"
                    f"Current plan: {m.get('plan')} · "
                    f"{'expires ' + exp if exp else 'no active plan'}\n\n"
                    "You can renew. Send /plans or tell me the plan and employee "
                    "count.", "")
        st["stage"] = "disambiguate"
        lines = [f"I found {len(matches)} matches:"]
        for m in matches[:8]:
            lines.append(f"• {m.get('company')} — {m.get('contact_name')} "
                         f"({m.get('email')})")
        lines.append("\nPlease enter your email to confirm which one is you.")
        return ("\n".join(lines), "")

    if stage == "disambiguate" and not t.startswith("/"):
        email = raw.lower()[:255]
        hit = [m for m in st.get("matches", [])
               if (m.get("email") or "").lower() == email]
        if len(hit) == 1:
            m = hit[0]
            st["org_id"] = m["organization_id"]
            st["company"] = m.get("company", "")
            st["email"] = m.get("email", "")
            st["name"] = m.get("contact_name", "")
            st["stage"] = ""
            return (f"Confirmed: {m.get('company')} (org {m['organization_id']}).\n"
                    "Send /plans or tell me the plan and employee count to renew.",
                    "")
        st["stage"] = ""
        return ("Couldn't match that email. Type /renew to try again.", "")

    # ---- waiting for the transaction id after the QR was shown ----
    if stage == "await_txn":
        txn = raw
        if txn.startswith("/"):
            st["stage"] = ""
        elif len(txn) >= 6:
            plan = st.get("plan", "monthly")
            body = {"txn_id": txn, "plan": plan,
                    "seats": st.get("seats", 1), "confirm": True,
                    "months": PLANS.get(plan, {}).get("months", 1),
                    "billing_name": st.get("name", ""),
                    "billing_company": st.get("company", ""),
                    "billing_address": st.get("address", ""),
                    "billing_email": st.get("email", "")}
            if st.get("org_id"):
                body["organization_id"] = st["org_id"]
            try:
                res = _api("POST", "/api/payments/verify-txn", body)
            except Exception as e:
                return (f"Could not verify just now ({e}). Please try again by "
                        "sending the transaction id.", "")
            st["stage"] = "done"
            st["payment_id"] = res.get("payment_id")
            exp = res.get("expiry", "")[:10]
            return ("✅ Payment verified! Your subscription is active.\n"
                    f"Name: {res.get('billing_name') or st.get('name')}\n"
                    f"Company: {res.get('billing_company') or st.get('company')}\n"
                    f"Email: {res.get('billing_email') or st.get('email')}\n"
                    f"Plan: {res.get('plan')} · Seats: {res.get('seats')} · "
                    f"{res.get('months')} month(s)\n"
                    f"Paid: ₹{res.get('amount')} · Txn: {txn}\n"
                    f"Valid: {str(res.get('start'))[:10]} → {exp}\n"
                    f"Entitlement: {res.get('entitlement_id')}\n\n"
                    "Here is your bill 👇", "bill")
        else:
            return ("Please send the full transaction id / UTR number "
                    "(at least 6 characters).", "")

    # ---- commands ----
    if t in ("/start", "/help", "hi", "hello"):
        st["stage"] = "choose_type"
        return ("Welcome to WorkPulse! 👋\n\n"
                "Are you a NEW purchaser or an EXISTING customer?\n"
                "Type 'new' or 'existing'.", "")
    if t in ("new", "/new", "new purchaser"):
        st["stage"] = "new_name"
        st.pop("org_id", None)
        return ("Let's set up your new account. What is your full name?", "")
    if t in ("existing", "/renew", "renew", "existing customer"):
        if st.get("org_id"):
            return ("Send /monthly or /annual, then tell me how many employees.", "")
        st["stage"] = "find_existing"
        return ("Send your company name, the person's name, or your email — "
                "any one — and I'll find your account.", "")
    if t == "/plans":
        return ("Monthly: ₹125/employee/31 days (1 month)\n"
                "Annual: ₹1375/employee/365 days (12 months)\n\n"
                "Reply with /monthly or /annual, then the employee count.", "")
    if t.startswith("/monthly") or t.startswith("/annual"):
        st["plan"] = "annual" if t.startswith("/annual") else "monthly"
        st.pop("seats", None)
        st["stage"] = ""
        return (f"{st['plan'].title()} selected. How many employees? (e.g. 10)", "")
    if t.isdigit() and st.get("plan"):
        seats = max(1, int(t))
        st["seats"] = seats
        return (quote(st["plan"], seats) +
                "\n\nReply CONFIRM to get the payment QR and complete purchase.",
                "")
    if t == "confirm":
        plan = st.get("plan", "monthly")
        seats = st.get("seats", 0)
        if not seats:
            return ("First tell me the plan and employee count "
                    "(e.g. /monthly then 10).", "")
        st["stage"] = "await_txn"
        return ("Here is the payment QR. Scan it with your HR/bank app to pay "
                f"₹{round(PLANS[plan]['unit_price'] * seats, 2)}.\n\n"
                "After paying, send me the Transaction ID / UTR number so I can "
                "verify and activate your subscription.", "qr")
    if t == "/status":
        if st.get("org_id"):
            return (f"Account: {st.get('company')} (org {st.get('org_id')})\n"
                    f"Email: {st.get('email')}\n"
                    "Send /renew to extend your subscription.", "")
        return ("You have no active subscription yet. Use /new to get started.", "")
    if t == "/support":
        return ("Support: support@workpulse.com", "")
    return ("I didn't understand. Try /plans, /new, or /renew.", "")


def handle(text: str) -> str:                       # kept for dry-run / tests
    return respond(0, text)[0]


def run_stub():
    print("WorkPulse Telegram bot - DRY RUN (no TELEGRAM_BOT_TOKEN set).")
    print("Type: new / existing, or /plans, /monthly, 10, confirm. Ctrl+C to exit.\n")
    while True:
        try:
            msg = input("you> ")
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        reply, action = respond(0, msg)
        print("bot>", reply, (f"[{action}]" if action else ""), "\n")


def _download(url: str, dest: str) -> bool:
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=40) as r, open(dest, "wb") as f:
            f.write(r.read())
        return True
    except Exception:
        return False


def run_telegram():
    from telegram import Update
    from telegram.ext import (Application, CommandHandler, MessageHandler,
                              ContextTypes, filters)
    from telegram.request import HTTPXRequest

    async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat.id
        reply, action = respond(chat, update.message.text or "")
        if action == "qr" and os.path.isfile(QR_PATH):
            with open(QR_PATH, "rb") as photo:
                await update.message.reply_photo(photo, caption=reply)
        else:
            await update.message.reply_text(reply)

        if action == "bill":
            pid = STATE.get(chat, {}).get("payment_id")
            if pid:
                bill = os.path.join(os.path.dirname(QR_PATH), f"bill_{pid}.pdf")
                if _download(f"{API_BASE}/api/payments/bill/{pid}", bill):
                    with open(bill, "rb") as f:
                        await update.message.reply_document(
                            f, filename=f"WorkPulse_Bill_{pid}.pdf",
                            caption="Your bill / receipt 🧾")
            if os.path.isfile(KIT_PATH):
                with open(KIT_PATH, "rb") as z:
                    await update.message.reply_document(
                        z, filename="WorkPulse-Kit.zip",
                        caption="Your WorkPulse employee kit. Install steps inside.")
            await update.message.reply_text(
                "Thank you! Your subscription is active. Use /status anytime. "
                "Renew with /renew before expiry.")

    request = HTTPXRequest(connect_timeout=30, read_timeout=60, write_timeout=60,
                           pool_timeout=30)
    app = (Application.builder().token(BOT_TOKEN).request(request)
           .get_updates_request(request).build())
    for cmd in ("start", "help", "plans", "monthly", "annual", "status",
                "renew", "new", "support"):
        app.add_handler(CommandHandler(cmd, on_text))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    print("Telegram bot running (polling)...")
    app.run_polling()


if __name__ == "__main__":
    if BOT_TOKEN:
        run_telegram()
    else:
        run_stub()