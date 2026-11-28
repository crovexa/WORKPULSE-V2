"""Smoke test for new endpoints: maintenance + txn verify + bill."""
import json
import urllib.request

B = "http://127.0.0.1:8000"


def call(method, path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(B + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        ct = r.headers.get("Content-Type", "")
        return raw if "pdf" in ct else json.loads(raw)


h = call("POST", "/api/auth/login", body={"email": "holder@workpulse.com", "password": "Holder@123"})
hh = h["access_token"]

print("maintenance before:", call("GET", "/api/holder/maintenance", hh))
print("enable:", call("POST", "/api/holder/maintenance", hh, {"enabled": True, "scope": "all", "window": "2h"}))
print("maintenance after:", call("GET", "/api/holder/maintenance", hh))
print("disable:", call("POST", "/api/holder/maintenance", hh, {"enabled": False}))

# txn flow (QR): submit + confirm
print("verify (record):", call("POST", "/api/payments/verify-txn", body={"txn_id": "UTR123456789", "plan": "monthly", "seats": 3}))
res = call("POST", "/api/payments/verify-txn", body={"txn_id": "UTR123456789", "plan": "monthly", "seats": 3, "confirm": True})
print("verify (confirm):", res)
pid = res["payment_id"]
bill = call("GET", f"/api/payments/bill/{pid}")
print("bill bytes:", len(bill))
print("ALL NEW-ENDPOINT TESTS PASSED")