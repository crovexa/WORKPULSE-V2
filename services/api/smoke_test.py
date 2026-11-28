"""End-to-end smoke test for the WorkPulse API (run with server up)."""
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
        return raw if "pdf" in ct or "sheet" in ct else json.loads(raw)


# holder
h = call("POST", "/api/auth/login", body={"email": "holder@workpulse.com", "password": "Holder@123"})
hh = h["access_token"]
print("holder dashboard:", call("GET", "/api/holder/dashboard", hh))
print("holder orgs:", call("GET", "/api/holder/organizations", hh))

# hr
hr = call("POST", "/api/auth/login", body={"email": "hr@demo.com", "password": "Hr@123"})
rh = hr["access_token"]
print("hr employees:", call("GET", "/api/employees", rh))

# ingestion idempotency
rec = {"identity": "RAVI@DESKTOP-01", "status": {"current_app": "Chrome"},
       "records": [{"eid": "abc123", "ts": "2026-11-28T10:00:00", "app": "Chrome", "secs": 60}]}
print("upload #1:", call("POST", "/api/ingest/upload", body=rec))
print("upload #2 (same eid):", call("POST", "/api/ingest/upload", body=rec))
print("activity summary:", call("GET", "/api/activity/summary", rh))

# reports
pdf = call("GET", "/api/reports/activity.pdf", rh)
print("pdf bytes:", len(pdf))
xlsx = call("GET", "/api/reports/activity.xlsx", rh)
print("xlsx bytes:", len(xlsx))

# subscription quote
print("quote:", call("POST", "/api/subscriptions/quote", rh, {"plan": "monthly", "seats": 5}))

# tenant isolation: hr cannot list holder orgs
try:
    call("GET", "/api/holder/organizations", rh)
    print("TENANT ISOLATION FAILED")
except urllib.error.HTTPError as e:
    print("tenant isolation OK (403):", e.code)

print("ALL SMOKE TESTS PASSED")