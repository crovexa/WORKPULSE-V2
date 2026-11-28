import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import { Spinner } from "./ui";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Employees from "./pages/Employees";
import Reports from "./pages/Reports";

const NAV = [
  { to: "/", label: "Live Dashboard", end: true },
  { to: "/employees", label: "Employees & Devices" },
  { to: "/reports", label: "Reports" },
];

export default function App() {
  const { me, loading, logout } = useAuth();
  if (loading)
    return (
      <div className="flex items-center justify-center min-h-screen">
        <Spinner />
      </div>
    );
  if (!me) return <Login />;

  return (
    <div className="flex min-h-screen">
      <aside className="w-64 glass rounded-r-2xl p-4 flex flex-col gap-2">
        <div className="flex items-center gap-2 mb-4">
          <img src="/workpulse_logo.png" className="w-9 h-9 rounded-lg" alt="logo" />
          <div>
            <div className="font-bold text-lg accent-text leading-none">WorkPulse</div>
            <div className="text-[10px] text-gray-400 uppercase tracking-widest">
              HR Dashboard
            </div>
          </div>
        </div>
        {NAV.map((n) => (
          <NavLink
            key={n.to}
            to={n.to}
            end={n.end}
            className={({ isActive }) =>
              `px-3 py-2 rounded-xl text-sm transition ${
                isActive ? "btn-accent text-white" : "text-gray-300 hover:bg-white/5"
              }`
            }
          >
            {n.label}
          </NavLink>
        ))}
        <div className="mt-auto pt-4 border-t border-white/10 text-sm">
          <div className="text-gray-300 truncate">{me.email}</div>
          <div className="text-xs text-gray-500 mb-2">org #{me.organization_id}</div>
          <button
            onClick={logout}
            className="w-full px-3 py-2 rounded-xl bg-red-500/20 text-red-300 hover:bg-red-500/30"
          >
            Sign out
          </button>
        </div>
      </aside>
      <main className="flex-1 p-6 overflow-y-auto">
        <div className="max-w-5xl mx-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/employees" element={<Employees />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}