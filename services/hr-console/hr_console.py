r"""WorkPulse V2 - HR Console (command-line GUI, NOT a website).

The HR / admin runs THIS in a terminal (like V1's HRAdmin.exe). It talks to the
V2 backend over HTTPS/HTTP with a JWT login and renders live dashboards using
the `rich` library. No browser, no local database.

Screens:
  1) Dashboard        - who is online, current app, device health (live)
  2) Live Watch       - dashboard auto-refreshing until a key is pressed
  3) Worker detail    - one device: apps used + browser + events (live)
  4) Alerts           - offline / unhealthy agents
  5) Audit trail      - server-side record of privileged actions
  6) Reports          - download the org activity PDF
  7) Settings         - server URL + login (saved to hr_console_config.json)
  0) Exit

Config (env overrides file):
  WP_API_BASE   default http://127.0.0.1:8000
  WP_HR_EMAIL   default hr@demo.com
  WP_HR_PASSWORD
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request
import urllib.parse

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich import box
except Exception:                                   # very old Python without rich
    Console = None

try:
    import msvcrt                                  # Windows key poll (live watch)
except Exception:
    msvcrt = None

console = Console() if Console else None

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
try:
    os.system("")
except Exception:
    pass

ACTIVE_WINDOW = 180


def app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_PATH = os.path.join(app_dir(), "hr_console_config.json")
DEFAULT_CFG = {
    "api_base": os.environ.get("WP_API_BASE", "https://workpulse-api-4ac4.onrender.com"),
    "email": os.environ.get("WP_HR_EMAIL", "hr@demo.com"),
    "password": os.environ.get("WP_HR_PASSWORD", "Hr@123"),
    "token": "",
}


def load_cfg() -> dict:
    cfg = dict(DEFAULT_CFG)
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_cfg(cfg: dict):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


# --------------------------------------------------------------------------- API
class Api:
    def __init__(self, cfg: dict):
        self.base = cfg["api_base"].rstrip("/")
        self.token = cfg.get("token", "")

    def _req(self, path: str, method="GET", body=None, timeout=20, raw=False):
        url = self.base + path
        data = json.dumps(body).encode() if body is not None else None
        headers = {}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if raw:
                return r.read()
            return json.loads(r.read().decode())

    def login(self, email, password):
        out = self._req("/api/auth/login", "POST",
                        {"email": email, "password": password})
        self.token = out["access_token"]
        return out

    def get(self, path, timeout=20):
        return self._req(path, "GET", timeout=timeout)

    def post(self, path, body, timeout=20):
        return self._req(path, "POST", body, timeout=timeout)

    def get_bytes(self, path, timeout=30):
        return self._req(path, "GET", timeout=timeout, raw=True)


# --------------------------------------------------------------------------- cache
_CACHE: dict = {}
_CACHE_T: dict = {}


def cached(key, fetch, max_age=5.0):
    val, ts = _CACHE.get(key), _CACHE_T.get(key, 0.0)
    if val is not None and time.time() - ts <= max_age:
        return val
    try:
        val = fetch()
    except Exception:
        return val
    _CACHE[key] = val
    _CACHE_T[key] = time.time()
    return val


# --------------------------------------------------------------------------- helpers
def hms(s) -> str:
    s = int(s)
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"


def state_of(dev: dict) -> str:
    if dev.get("status") == "disabled":
        return "DISABLED"
    last = dev.get("last_seen")
    if last:
        try:
            seen = dt.datetime.fromisoformat(str(last).replace("Z", ""))
            now = dt.datetime.now(seen.tzinfo) if seen.tzinfo else dt.datetime.now()
            if (now - seen).total_seconds() <= ACTIVE_WINDOW:
                return "ACTIVE"
            return "OFFLINE"
        except Exception:
            pass
    return "NO REPORT"


STATE_COLOR = {"ACTIVE": "green", "OFFLINE": "red", "DISABLED": "yellow",
               "NO REPORT": "grey"}


def pause():
    if console:
        console.input("\n[dim]Press Enter to return to menu...[/dim]")


def _kbhit():
    return bool(msvcrt and msvcrt.kbhit())


def _getch():
    if msvcrt:
        return msvcrt.getch()
    return b""


# --------------------------------------------------------------------------- data
def get_summary(api: Api):
    return cached("summary", lambda: api.get("/api/activity/summary"))


def get_devices(api: Api):
    return cached("devices", lambda: api.get("/api/devices") or [])


def get_live(api: Api, limit=25):
    return cached("live", lambda: api.get(f"/api/activity/live?limit={limit}"), 4.0)


def get_agents(api: Api):
    return cached("agents", lambda: api.get("/api/agents/") or [])


# --------------------------------------------------------------------------- screens
def render_dashboard(api: Api):
    s = get_summary(api) or {}
    devs = get_devices(api) or []
    console.rule(f"[bold cyan]DASHBOARD - {dt.date.today()}")
    console.print(f"  Employees: [bold]{s.get('employees', 0)}[/bold]   "
                  f"Devices: [bold]{s.get('devices', 0)}[/bold]   "
                  f"Online: [green]{s.get('online', 0)}[/green]")
    t = Table(box=box.ROUNDED, header_style="bold white on dark_blue")
    for c in ("Device", "Platform", "State", "Last seen"):
        t.add_column(c)
    for d in devs:
        st = state_of(d)
        t.add_row(str(d.get("identity", "?"))[:30], str(d.get("platform", ""))[:12],
                  f"[{STATE_COLOR.get(st,'white')}]{st}[/{STATE_COLOR.get(st,'white')}]",
                  str(d.get("last_seen", "-"))[:19])
    if not devs:
        console.print("[yellow]No devices enrolled yet.[/yellow]")
    else:
        console.print(t)

    live = get_live(api, 12) or []
    if live:
        lt = Table(title="LIVE ACTIVITY (newest first)", box=box.SIMPLE,
                   title_style="bold green")
        for c in ("Time", "Device", "Type", "Detail"):
            lt.add_column(c)
        for it in live[:12]:
            lt.add_row(str(it.get("ts", ""))[11:19] or str(it.get("ts", ""))[:10],
                       str(it.get("device", ""))[:22], str(it.get("type", "")),
                       (str(it.get("app", "")) + " " + str(it.get("detail", "")))[:40])
        console.print(lt)


def screen_live_watch(api: Api, refresh=8):
    console.print(f"[yellow]LIVE WATCH - refresh {refresh}s. Press any key to return...[/yellow]")
    while True:
        console.clear()
        render_dashboard(api)
        console.print(f"[yellow]LIVE WATCH - {refresh}s. Press any key to return...[/yellow]")
        deadline = time.time() + refresh
        while time.time() < deadline:
            if _kbhit():
                _getch()
                return
            time.sleep(0.2)


def screen_dashboard(api: Api):
    render_dashboard(api)
    ch = console.input("\n  [b]L[/b] = LIVE WATCH   [Enter] = back : ").strip().lower()
    if ch == "l":
        screen_live_watch(api)


def screen_worker_detail(api: Api):
    devs = get_devices(api) or []
    if not devs:
        console.print("[yellow]No devices reporting yet.[/yellow]"); pause(); return
    console.rule("[bold cyan]WORKER DETAIL")
    for i, d in enumerate(devs, 1):
        console.print(f"   {i}) {d.get('identity','?')}")
    ch = console.input("  Select device # (Enter = 1): ").strip()
    idx = 0
    if ch:
        try:
            idx = int(ch) - 1
        except ValueError:
            return
    if not (0 <= idx < len(devs)):
        console.print("bad choice"); pause(); return
    ident = devs[idx].get("identity", "")
    day = str(dt.date.today())
    console.print("[yellow]LIVE worker view - refresh 12s. Press any key to return...[/yellow]")
    time.sleep(1)
    while True:
        try:
            console.clear()
            recs = cached(f"rec::{ident}::{day}",
                          lambda: api.get(f"/api/activity/records?device="
                                          + urllib.parse.quote(ident) + f"&day={day}&limit=200"),
                          6.0) or []
            console.rule(f"[bold cyan]DETAIL - {ident} - {day}")
            apps = {}
            for r in recs:
                if r.get("type") == "app":
                    apps[r.get("app", "?")] = apps.get(r.get("app", "?"), 0) + 1
            at = Table(title="APPS SEEN TODAY", box=box.SIMPLE, title_style="bold cyan")
            at.add_column("Application"); at.add_column("Samples")
            for a, n in sorted(apps.items(), key=lambda x: -x[1]):
                at.add_row(a[:34], str(n))
            console.print(at)
            rt = Table(title="RECENT EVENTS (newest first)", box=box.SIMPLE,
                       title_style="bold green")
            for c in ("Time", "Type", "Detail"):
                rt.add_column(c)
            for r in recs[:25]:
                rt.add_row(str(r.get("ts", ""))[11:19] or str(r.get("ts", ""))[:10],
                           str(r.get("type", "")),
                           (str(r.get("app", "")) + " " + str(r.get("detail", "")))[:46])
            console.print(rt)
            console.print("[yellow]LIVE - 12s. Press any key to return...[/yellow]")
            deadline = time.time() + 12
            while time.time() < deadline:
                if _kbhit():
                    _getch(); return
                time.sleep(0.2)
        except KeyboardInterrupt:
            return


def screen_alerts(api: Api):
    console.rule("[bold red]PROTECTION & ALERTS")
    try:
        agents = get_agents(api) or []
    except Exception as e:
        console.print(f"[red]Backend not reachable ({e})[/red]"); pause(); return
    t = Table(box=box.SIMPLE, title_style="bold red")
    for c in ("Agent", "Platform", "Status", "Last heartbeat", "Diagnostic"):
        t.add_column(c)
    alerts = 0
    for a in agents:
        st = str(a.get("status", ""))
        if st != "healthy":
            alerts += 1
        t.add_row(str(a.get("agent_id", "?"))[:26], str(a.get("platform", ""))[:10],
                  f"[green]{st}[/green]" if st == "healthy" else f"[red]{st}[/red]",
                  str(a.get("last_heartbeat", "-"))[:19],
                  str(a.get("diagnostic", ""))[:34])
    console.print(t)
    console.print(f"  Unhealthy agents right now: [bold red]{alerts}[/bold red]")
    pause()


def screen_audit(api: Api):
    console.rule("[bold cyan]SECURITY & AUDIT TRAIL")
    try:
        rows = api.get("/api/audit/") or []
    except Exception as e:
        console.print(f"[red]Backend not reachable ({e})[/red]"); pause(); return
    if not rows:
        console.print("[yellow]No audit entries yet.[/yellow]"); pause(); return
    t = Table(box=box.SIMPLE, title_style="bold cyan")
    for c in ("Time", "Admin", "Action", "Target", "Org"):
        t.add_column(c)
    for r in rows[:100]:
        t.add_row(str(r.get("ts", ""))[:19], str(r.get("admin", ""))[:18],
                  str(r.get("action", ""))[:22], str(r.get("target", ""))[:30],
                  str(r.get("organization_id", "")))
    console.print(t)
    pause()


def screen_reports(api: Api):
    console.rule("[bold cyan]REPORTS")
    console.print("  1) Download activity PDF")
    ch = console.input("  Choice (Enter = 1): ").strip() or "1"
    if ch == "1":
        try:
            data = api.get_bytes("/api/reports/activity.pdf")
            out = os.path.join(app_dir(), f"activity_{dt.date.today()}.pdf")
            with open(out, "wb") as f:
                f.write(data)
            console.print(f"[green]PDF saved: {out}[/green]")
            try:
                os.startfile(out)  # noqa: S606
            except Exception:
                pass
        except Exception as e:
            console.print(f"[red]Report failed: {e}[/red]")
    pause()


def screen_settings(api_cfg: dict):
    while True:
        c = load_cfg()
        console.rule("[bold cyan]SETTINGS")
        console.print(f"  1) Server URL   : [green]{c['api_base']}[/green]")
        console.print(f"  2) HR email     : [green]{c['email']}[/green]")
        console.print(f"  3) Password     : [green]{'*' * len(c.get('password',''))}[/green]")
        console.print("  4) Save & re-login")
        console.print("  B) Back")
        ch = console.input("  Choice: ").strip().lower()
        if ch == "1":
            c["api_base"] = console.input("  Server URL: ").strip().strip('"') or c["api_base"]
            save_cfg(c)
        elif ch == "2":
            c["email"] = console.input("  HR email: ").strip().strip('"') or c["email"]
            save_cfg(c)
        elif ch == "3":
            c["password"] = console.input("  Password: ").strip() or c["password"]
            save_cfg(c)
        elif ch == "4":
            api_cfg["api_base"] = c["api_base"]
            return True
        elif ch == "b":
            return False


# --------------------------------------------------------------------------- banner + menu
BANNER = r"""
 __        ___     _   _                     ____         _
 \ \      / (_) __| | | |__   __ _  ___ _ __ |  _ \ _   _| | _____
  \ \ /\ / /| |/ _` | | '_ \ / _` |/ _ \ '__| | |_) | | | | |/ / __|
   \ V  V / | | (_| | | |_) | (_| |  __/ |    |  __/| |_| |   <|\__ \
    \_/\_/  |_|\__,_| |_.__/ \__,_|\___|_|    |_|    \__,_|_|\_\___/
       AI Workforce Intelligence & Security   -   V2  MONITOR . SECURE . EMPOWER
"""


def set_title():
    try:
        os.system("title WorkPulse V2 - HR Console")
    except Exception:
        pass


def do_login(cfg: dict) -> Api | None:
    api = Api(cfg)
    try:
        out = api.login(cfg["email"], cfg["password"])
        cfg["token"] = api.token
        save_cfg(cfg)
        console.print(f"[green]Logged in as {cfg['email']} (role {out.get('role')}).[/green]")
        return api
    except Exception as e:
        console.print(f"[red]Login failed: {e}[/red]")
        console.print("[yellow]Check server URL + credentials in Settings.[/yellow]")
        return None


def main():
    cfg = load_cfg()
    set_title()
    if console:
        console.print(Panel(BANNER, border_style="cyan"))
    api = do_login(cfg)
    if api is None:
        if screen_settings(cfg) is False:
            return
        api = do_login(cfg)
        if api is None:
            return
    while True:
        console.clear()
        console.print(Panel(BANNER, border_style="cyan"))
        console.print(f"  Server : [green]{cfg['api_base']}[/green]    "
                      f"User : [green]{cfg['email']}[/green]\n")
        console.print("  [b]1)[/b] Dashboard        (who is online - live)")
        console.print("  [b]2)[/b] Worker detail    (one device: apps + events - LIVE)")
        console.print("  [b]3)[/b] [bold red]Alerts[/bold red]           (offline / unhealthy agents)")
        console.print("  [b]4)[/b] Audit trail      (privileged actions log)")
        console.print("  [b]5)[/b] Reports          (download activity PDF)")
        console.print("  [b]6)[/b] Settings         (server URL + login)")
        console.print("  [b]0)[/b] Exit")
        ch = console.input("\n  Choose: ").strip()
        if ch == "1":
            screen_dashboard(api)
        elif ch == "2":
            screen_worker_detail(api)
        elif ch == "3":
            screen_alerts(api)
        elif ch == "4":
            screen_audit(api)
        elif ch == "5":
            screen_reports(api)
        elif ch == "6":
            if screen_settings(cfg):
                api = do_login(cfg) or api
        elif ch == "0":
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass