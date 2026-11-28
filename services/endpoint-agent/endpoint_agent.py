r"""WorkPulse V2 Endpoint Agent - real-time activity + health reporter.

Privacy-first: records ONLY the foreground application / browser tab and posts
non-sensitive heartbeats. NO keystrokes, passwords, clipboard, screenshots,
camera, mic or GPS.

Posts to the V2 backend:
  - activity  -> POST {API_BASE}/api/ingest/upload   {identity,status,records}
  - health     -> POST {API_BASE}/api/agents/{id}/heartbeat
Records carry an `eid` so the server dedups (idempotent, safe to retry).

Config via env:
  API_BASE     default http://127.0.0.1:8000
  WP_ORG_ID    default 1
  WP_INTERVAL  sample seconds (default 10)
  WP_HEARTBEAT heartbeat seconds (default 30)
"""
import ctypes
import ctypes.wintypes
import datetime as dt
import getpass
import json
import os
import socket
import time
import urllib.request
import uuid

API_BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000").rstrip("/")
ORG_ID = int(os.environ.get("WP_ORG_ID", "1"))
INTERVAL = max(2, int(os.environ.get("WP_INTERVAL", "10")))
HEARTBEAT = max(5, int(os.environ.get("WP_HEARTBEAT", "30")))

IDENTITY = f"{getpass.getuser()}@{socket.gethostname()}"
AGENT_ID = IDENTITY

FRIENDLY = {
    "chrome.exe": "Google Chrome", "msedge.exe": "Microsoft Edge",
    "firefox.exe": "Firefox", "explorer.exe": "File Explorer",
    "notepad.exe": "Notepad", "winword.exe": "Microsoft Word",
    "excel.exe": "Microsoft Excel", "powerpnt.exe": "PowerPoint",
    "outlook.exe": "Outlook", "teams.exe": "Teams", "code.exe": "VS Code",
    "cmd.exe": "Command Prompt", "powershell.exe": "PowerShell",
    "spotify.exe": "Spotify", "vlc.exe": "VLC", "python.exe": "Python",
}

try:
    user32 = ctypes.windll.user32
except Exception:  # non-Windows dev: degrade gracefully
    user32 = None


def log(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def post(path: str, payload: dict, timeout: int = 15) -> bool:
    try:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            API_BASE + path, data=body,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 300
    except Exception as e:
        log(f"post {path} failed: {e}")
        return False


def foreground():
    """Return (exe, title) of the active window, or None."""
    if not user32:
        return None
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value.strip()
        pid = ctypes.wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe = "unknown.exe"
        try:
            import psutil
            exe = psutil.Process(pid.value).name()
        except Exception:
            pass
        return exe, (title or exe)
    except Exception as e:
        log(f"foreground error: {e}")
        return None


def chrome_tab(title: str):
    suffix = " - Google Chrome"
    if title.endswith(suffix):
        tab = title[: -len(suffix)].strip()
        return tab if tab and tab.lower() != "new tab" else "New Tab"
    return None


def heartbeat(status: str, diagnostic: str):
    post(f"/api/agents/{AGENT_ID}/heartbeat", {
        "organization_id": ORG_ID, "platform": os.environ.get("OS", "windows"),
        "version": "2.0.0", "status": status, "diagnostic": diagnostic[:1000],
    })


def run():
    log(f"Endpoint agent {IDENTITY} -> {API_BASE} (org {ORG_ID}, {INTERVAL}s)")
    last_beat = 0.0
    last_app = None
    fails = 0
    while True:
        try:
            fg = foreground()
            if fg:
                exe, title = fg
                app = FRIENDLY.get(exe.lower(), exe)
                tab = chrome_tab(title) if exe.lower().startswith("chrome") else None
                rec = {
                    "eid": uuid.uuid4().hex,
                    "ts": dt.datetime.now().isoformat(timespec="seconds"),
                    "kind": "", "app": app, "title": title[:200],
                    "tab": (tab or "")[:200], "secs": INTERVAL,
                }
                ok = post("/api/ingest/upload", {
                    "identity": IDENTITY,
                    "status": {"platform": "windows", "current_app": app,
                               "current_title": title[:120],
                               "last_seen": rec["ts"]},
                    "records": [rec],
                })
                fails = 0 if ok else fails + 1
                if app != last_app:
                    log(f"app -> {app}  |  {title[:60]}")
                    last_app = app
            now = time.time()
            if now - last_beat >= HEARTBEAT:
                last_beat = now
                heartbeat("healthy" if fails < 3 else "degraded",
                          f"sampled ok, consecutive post fails={fails}")
        except Exception as e:
            log(f"cycle error: {e}")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        log("stopped")