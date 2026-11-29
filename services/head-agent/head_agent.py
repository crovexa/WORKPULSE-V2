r"""WorkPulse Head Agent - coordinator & health supervisor (the "mesh brain").

Runs centrally and coordinates all endpoint agents so they work together:

  - Polls every endpoint agent's health (heartbeats) and aggregates status.
  - Detects unhealthy/stale agents and can enqueue mesh tasks (collect/restart).
  - Exposes a tiny local dashboard line so the operator sees the whole fleet.
  - Never performs destructive actions autonomously - restart/collect are the
    only tasks it dispatches, and every dispatch is audited server-side.

Env:
  API_BASE        default http://127.0.0.1:8000
  HEAD_AGENT_TOKEN  holder/hr JWT (needed to read inventory + enqueue tasks)
  HEAD_AGENT_INTERVAL  seconds (default 30)
"""
import os
import time
import urllib.request
import json

API_BASE = os.environ.get("API_BASE", "https://workpulse-api-4ac4.onrender.com").rstrip("/")
INTERVAL = int(os.environ.get("HEAD_AGENT_INTERVAL", "30"))
TOKEN = os.environ.get("HEAD_AGENT_TOKEN", "")


def _headers(extra=None):
    h = {"Content-Type": "application/json"}
    if TOKEN:
        h["Authorization"] = "Bearer " + TOKEN
    if extra:
        h.update(extra)
    return h


def api(path: str, method="GET", body=None, timeout=15):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API_BASE + path, data=data, method=method,
                                 headers=_headers())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def dispatch(agent_id: str, action: str, reason: str = ""):
    try:
        api(f"/api/agents/{agent_id}/tasks", "POST",
            {"action": action, "reason": reason})
        return True
    except Exception as e:
        print(f"  ! dispatch {action}->{agent_id} failed: {e}")
        return False


def run():
    print(f"Head Agent (coordinator) starting; interval {INTERVAL}s, API {API_BASE}")
    if not TOKEN:
        print("  ! HEAD_AGENT_TOKEN not set - inventory/task dispatch disabled "
              "(health probe only).")
    fails = 0
    while True:
        try:
            api("/healthz")
            agents = []
            if TOKEN:
                try:
                    agents = api("/api/agents/") or []
                except Exception:
                    agents = []
            unhealthy = [a for a in agents if a.get("status") != "healthy"]
            # auto-collect diagnostics from unhealthy agents (mesh self-heal)
            for a in unhealthy[:3]:
                dispatch(a.get("agent_id", ""), "collect",
                         "head-agent auto-diagnostics")
            print(f"[{time.strftime('%H:%M:%S')}] agents={len(agents)} "
                  f"unhealthy={len(unhealthy)}"
                  + (f" -> dispatched collect to {len(unhealthy[:3])}"
                     if unhealthy else ""))
            fails = 0
        except Exception as e:
            fails += 1
            backoff = min(300, 5 * (2 ** min(fails, 6)))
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