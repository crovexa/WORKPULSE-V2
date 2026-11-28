"""Payment worker (V2) - verifies provider webhooks and activates subscriptions.

The real gateway (provided later by the owner) is integrated in the API's
payments router (create_checkout / webhook). This worker shows how a provider
callback is forwarded to the API for signature-verified activation.

In STUB mode it just prints the payload it would forward.
"""
import os
import json
import urllib.request

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
WEBHOOK_SECRET = os.environ.get("PAYMENT_WEBHOOK_SECRET", "")


def forward(payload: dict, signature: str = "") -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        API_BASE + "/api/payments/webhook", data=body, method="POST",
        headers={"Content-Type": "application/json", "X-Signature": signature})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def demo():
    print("Payment worker - STUB demo (no live provider).")
    sample = {"order_id": "order_demo123", "status": "paid"}
    print("Would forward:", sample)
    try:
        print("API response:", forward(sample))
    except Exception as e:
        print("API not reachable (start the backend first):", e)


if __name__ == "__main__":
    demo()