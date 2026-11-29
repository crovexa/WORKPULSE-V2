import { useState } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import { useTheme, Theme } from "./theme";
import { Spinner } from "./ui";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Payments from "./pages/Payments";
import Admins from "./pages/Admins";
import Storage from "./pages/Storage";
import Agents from "./pages/Agents";
import Settings from "./pages/Settings";
import Organizations from "./pages/Organizations";
import Employees from "./pages/Employees";
import Subscriptions from "./pages/Subscriptions";
import Updates from "./pages/Updates";
import Infrastructure from "./pages/Infrastructure";
import Security from "./pages/Security";
import Support from "./pages/Support";
import Notifications from "./pages/Notifications";

type NavItem = { to: string; label: string; icon: string; end?: boolean };
type NavGroup = { label: string; items: NavItem[] };

const NAV: NavGroup[] = [
  {
    label: "Command",
    items: [
      { to: "/", label: "Overview", icon: "◉", end: true },
      { to: "/organizations", label: "Organizations", icon: "🏢" },
      { to: "/admins", label: "Administrators", icon: "👤" },
      { to: "/employees", label: "Employees & Licenses", icon: "🔑" },
    ],
  },
  {
    label: "Revenue",
    items: [
      { to: "/subscriptions", label: "Subscriptions", icon: "🔄" },
      { to: "/payments", label: "Finance & Payments", icon: "💰" },
    ],
  },
  {
    label: "Platform",
    items: [
      { to: "/agents", label: "Agent Intelligence", icon: "🤖" },
      { to: "/updates", label: "Update Centre", icon: "⬆️" },
      { to: "/infrastructure", label: "Infrastructure", icon: "🛠️" },
      { to: "/storage", label: "Storage Management", icon: "🗄️" },
    ],
  },
  {
    label: "Trust",
    items: [
      { to: "/security", label: "Security & Audit", icon: "🛡️" },
      { to: "/support", label: "Support Centre", icon: "🎫" },
      { to: "/notifications", label: "Notifications", icon: "🔔" },
      { to: "/settings", label: "Settings", icon: "⚙️" },
    ],
  },
];

function ThemeSwitcher() {
  const { theme, setTheme } = useTheme();
  const opts: { k: Theme; label: string }[] = [
    { k: "dark", label: "Dark" },
    { k: "vampire", label: "Vampire" },
    { k: "light", label: "Light" },
  ];
  return (
    <div className="flex gap-1 p-1 rounded-xl" style={{ background: "var(--panel-strong)" }}>
      {opts.map((o) => (
        <button
          key={o.k}
          onClick={() => setTheme(o.k)}
          className="text-xs px-2 py-1 rounded-lg transition"
          style={{
            background: theme === o.k ? "var(--accent-soft)" : "transparent",
            color: theme === o.k ? "var(--accent2)" : "var(--text-dim)",
            boxShadow: theme === o.k ? "inset 0 0 0 1px var(--border-neon)" : "none",
          }}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export default function App() {
  const { me, loading, logout } = useAuth();
  const [collapsed, setCollapsed] = useState(false);

  if (loading)
    return (
      <div className="flex items-center justify-center min-h-screen">
        <Spinner />
      </div>
    );

  if (!me) return <Login />;

  return (
    <div className="flex min-h-screen">
      <aside
        className="glass flex flex-col gap-1 transition-all duration-300"
        style={{
          width: collapsed ? 76 : 264,
          borderRadius: "0 20px 20px 0",
          padding: 16,
        }}
      >
        <div className="flex items-center gap-2 mb-3">
          <img src="/workpulse_logo.png" alt="logo" className="rounded-lg" style={{ width: 36, height: 36 }} />
          {!collapsed && (
            <div className="slide-in">
              <div className="font-bold text-lg accent-text leading-none">WorkPulse</div>
              <div className="text-[10px] uppercase tracking-widest text-faint">Holder Command</div>
            </div>
          )}
        </div>

        <nav className="flex-1 overflow-y-auto" style={{ marginTop: 4 }}>
          {NAV.map((group) => (
            <div key={group.label}>
              {!collapsed && <div className="nav-group-label">{group.label}</div>}
              {group.items.map((n) => (
                <NavLink
                  key={n.to}
                  to={n.to}
                  end={n.end}
                  className={({ isActive }) =>
                    `nav-link ${isActive ? "active" : ""} ${collapsed ? "justify-center" : ""}`
                  }
                  title={collapsed ? n.label : undefined}
                >
                  <span style={{ fontSize: 16, width: 18, textAlign: "center" }}>{n.icon}</span>
                  {!collapsed && <span>{n.label}</span>}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="pt-3 mt-2" style={{ borderTop: "1px solid var(--border)" }}>
          {!collapsed && (
            <div className="mb-3">
              <ThemeSwitcher />
            </div>
          )}
          <div className="flex items-center gap-2">
            <button
              onClick={() => setCollapsed((c) => !c)}
              className="btn-ghost rounded-xl"
              style={{ padding: "8px 10px", fontSize: 14 }}
              title="Toggle sidebar"
            >
              {collapsed ? "»" : "«"}
            </button>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <div className="text-sm truncate" style={{ color: "var(--text)" }}>{me.email}</div>
                <div className="text-[11px] text-faint">role: {me.role}</div>
              </div>
            )}
          </div>
          {!collapsed && (
            <button
              onClick={logout}
              className="w-full mt-2 text-sm rounded-xl"
              style={{ padding: "8px 12px", background: "var(--accent-soft)", color: "var(--bad)" }}
            >
              Sign out
            </button>
          )}
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto" style={{ padding: 24 }}>
        <div className="max-w-7xl mx-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/organizations" element={<Organizations />} />
            <Route path="/admins" element={<Admins />} />
            <Route path="/employees" element={<Employees />} />
            <Route path="/subscriptions" element={<Subscriptions />} />
            <Route path="/payments" element={<Payments />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/updates" element={<Updates />} />
            <Route path="/infrastructure" element={<Infrastructure />} />
            <Route path="/storage" element={<Storage />} />
            <Route path="/security" element={<Security />} />
            <Route path="/support" element={<Support />} />
            <Route path="/notifications" element={<Notifications />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}