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
import sys
import time
import urllib.request
import uuid

API_BASE = os.environ.get("API_BASE", "https://workpulse-api-4ac4.onrender.com").rstrip("/")
ORG_ID = int(os.environ.get("WP_ORG_ID", "1"))
INTERVAL = max(2, int(os.environ.get("WP_INTERVAL", "10")))
HEARTBEAT = max(5, int(os.environ.get("WP_HEARTBEAT", "30")))
AGENT_TOKEN = os.environ.get("WP_AGENT_TOKEN", "")     # JWT for authed calls
SELF_UPDATE = os.environ.get("WP_SELF_UPDATE", "1") == "1"
VERSION = os.environ.get("WP_AGENT_VERSION", "2.0.0")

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


def _headers(extra=None):
    h = {"Content-Type": "application/json"}
    if AGENT_TOKEN:
        h["Authorization"] = "Bearer " + AGENT_TOKEN
    if extra:
        h.update(extra)
    return h


def post(path: str, payload: dict, timeout: int = 15) -> bool:
    try:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(API_BASE + path, data=body,
                                     headers=_headers())
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 300
    except Exception as e:
        log(f"post {path} failed: {e}")
        return False


def get(path: str, timeout: int = 15):
    try:
        req = urllib.request.Request(API_BASE + path, headers=_headers())
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        log(f"get {path} failed: {e}")
        return None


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
        "version": VERSION, "status": status, "diagnostic": diagnostic[:1000],
    })


def check_self_update() -> bool:
    """Ask the backend if a newer agent release exists; if so, download + apply.

    This is the 'auto bug-fix' capability: when the holder publishes a new
    release, every agent pulls it on its next check and restarts into it.
    Returns True if an update was applied (caller should exit to restart).
    """
    if not SELF_UPDATE:
        return False
    info = get(f"/api/releases/check?platform=windows&current={VERSION}")
    if not info or not info.get("update_available"):
        return False
    new_ver = info.get("version", "?")
    url = info.get("url", "")
    log(f"self-update available: {VERSION} -> {new_ver}; downloading...")
    try:
        data = _download(url)
        if not data:
            return False
        # verify sha256 if provided
        if info.get("sha256"):
            import hashlib
            if hashlib.sha256(data).hexdigest() != info["sha256"]:
                log("self-update sha256 mismatch - aborting")
                return False
        target = os.path.abspath(__file__)
        new_path = target + ".new"
        with open(new_path, "wb") as f:
            f.write(data)
        os.replace(new_path, target)          # atomic swap
        log(f"self-update applied ({new_ver}); restarting...")
        # relaunch detached, then exit so the watchdog/launcher restarts us
        try:
            import subprocess
            subprocess.Popen([sys.executable, target],
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            pass
        return True
    except Exception as e:
        log(f"self-update failed: {e}")
        return False


def _download(path: str, timeout: int = 60):
    try:
        req = urllib.request.Request(API_BASE + path, headers=_headers())
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception as e:
        log(f"download {path} failed: {e}")
        return None


def run_mesh_tasks():
    """Pull + execute coordinator tasks (the 'agents working together' mesh).

    The head agent enqueues tasks (e.g. 'restart', 'collect', 'apply-config');
    each endpoint agent claims and reports them. Non-destructive by default.
    """
    if not AGENT_TOKEN:
        return
    tasks = get(f"/api/agents/{AGENT_ID}/tasks") or []
    for t in tasks:
        action = str(t.get("action", ""))
        ok = True
        if action == "restart":
            log("mesh task: restart requested (self-reexec)")
            try:
                import subprocess
                subprocess.Popen([sys.executable, os.path.abspath(__file__)])
            except Exception:
                ok = False
            return  # restart now
        elif action == "collect":
            log("mesh task: collect diagnostics")
        else:
            log(f"mesh task: unknown action '{action}' (ignored)")
        post(f"/api/agents/{AGENT_ID}/tasks/{t.get('task_id')}/ack",
             {"ok": ok, "action": action})


def run():
    log(f"Endpoint agent {IDENTITY} v{VERSION} -> {API_BASE} (org {ORG_ID}, {INTERVAL}s)")
    last_beat = 0.0
    last_app = None
    last_update = 0.0
    fails = 0
    while True:
        try:
            # self-update check every ~5 min; restart if applied
            now0 = time.time()
            if now0 - last_update >= 300:
                last_update = now0
                if check_self_update():
                    return                       # applied -> process exits, relaunched
            # mesh tasks (coordinator -> agents)
            run_mesh_tasks()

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