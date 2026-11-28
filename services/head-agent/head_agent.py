"""Head Agent - coordinator & health supervisor (V2, stub-safe).

Monitors agent heartbeats via the API, retries transient failures with bounded
backoff, and records non-sensitive diagnostics. It NEVER performs destructive
actions autonomously - those require holder approval (audited).

Runs in DRY-RUN mode when API_BASE is unreachable so it's safe to start.
"""
import os
import time
import urllib.request
import json

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
INTERVAL = int(os.environ.get("HEAD_AGENT_INTERVAL", "30"))
SERVICE_TOKEN = os.environ.get("HEAD_AGENT_TOKEN", "")   # optional holder/hr JWT


def api(path: str):
    req = urllib.request.Request(API_BASE + path)
    if SERVICE_TOKEN:
        req.add_header("Authorization", "Bearer " + SERVICE_TOKEN)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())


def run():
    print(f"Head Agent starting (interval {INTERVAL}s, API {API_BASE})")
    fails = 0
    while True:
        try:
            api("/healthz")                       # public health probe
            agents = []
            if SERVICE_TOKEN:                     # inventory needs auth
                try:
                    agents = api("/api/agents/")
                except Exception:
                    agents = []
            unhealthy = [a for a in agents if a.get("status") != "healthy"]
            print(f"[{time.strftime('%H:%M:%S')}] API ok; agents={len(agents)} "
                  f"unhealthy={len(unhealthy)}")
            fails = 0
        except Exception as e:
            fails += 1
            backoff = min(300, 5 * (2 ** min(fails, 6)))   # bounded exp backoff
            print(f"[{time.strftime('%H:%M:%S')}] API unreachable ({e}); "
                  f"retry in {backoff}s")
            time.sleep(backoff)
            continue
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        print("Head Agent stopped")