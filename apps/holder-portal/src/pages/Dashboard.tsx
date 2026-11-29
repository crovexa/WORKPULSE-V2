import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Card, StatCard, AreaChart, Donut, Spinner, ErrorState, Badge } from "../ui";

interface Dash {
  organizations: number;
  admins: number;
  employees: number;
  devices: number;
  devices_online: number;
  devices_offline: number;
  active_subscriptions: number;
  expired_subscriptions: number;
  revenue: number;
  mrr: number;
  payments_pending: number;
  payments_failed: number;
  payments_paid: number;
  agents_total: number;
  agents_online: number;
  agents_unhealthy: number;
  revenue_series: { date: string; amount: number }[];
}
interface LiveItem { ts: string; device: string; type: string; app: string; detail: string }

const inr = (n: number) =>
  "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });

export default function Dashboard() {
  const nav = useNavigate();
  const [d, setD] = useState<Dash | null>(null);
  const [live, setLive] = useState<LiveItem[]>([]);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    setErr("");
    api<Dash>("/api/holder/dashboard")
      .then(setD)
      .catch((e) => setErr(e.message || "Failed to load"))
      .finally(() => setLoading(false));
    api<LiveItem[]>("/api/activity/live?limit=14").then(setLive).catch(() => {});
  };
  useEffect(() => {
    load();
    const t = setInterval(() => {
      api<Dash>("/api/holder/dashboard").then(setD).catch(() => {});
      api<LiveItem[]>("/api/activity/live?limit=14").then(setLive).catch(() => {});
    }, 8000);
    return () => clearInterval(t);
  }, []);

  if (loading && !d)
    return (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="skeleton" style={{ height: 96 }} />
        ))}
      </div>
    );
  if (err && !d) return <ErrorState message={err} onRetry={load} />;
  if (!d) return null;

  const series = (d.revenue_series || []).map((p) => ({ label: p.date, value: p.amount }));
  const maxSeries = Math.max(1, ...series.map((s) => s.value));

  return (
    <div className="space-y-6">
      {/* Hero */}
      <div className="card glass-hover p-6 fade-in flex items-center justify-between flex-wrap gap-4"
        style={{ background: "linear-gradient(120deg, var(--accent-soft), transparent)" }}>
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="pulse-dot" />
            <span className="text-xs uppercase tracking-widest text-dim">Live command centre</span>
          </div>
          <h1 className="text-2xl font-extrabold" style={{ color: "var(--text)" }}>
            Platform Overview
          </h1>
          <p className="text-sm text-dim mt-1">
            Real-time control of the entire WorkPulse ecosystem.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge color="good">{d.agents_online} agents online</Badge>
          <Badge color={d.payments_pending > 0 ? "warn" : "info"}>
            {d.payments_pending} pending payments
          </Badge>
        </div>
      </div>

      {/* Stat grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Organizations" value={d.organizations} icon="🏢" onClick={() => nav("/organizations")} />
        <StatCard label="Administrators" value={d.admins} icon="👤" onClick={() => nav("/admins")} />
        <StatCard label="Employees" value={d.employees} icon="🔑" onClick={() => nav("/employees")} />
        <StatCard label="Devices" value={d.devices} icon="🖥️" onClick={() => nav("/agents")} />
        <StatCard label="Active Subscriptions" value={d.active_subscriptions} icon="🔄" accent onClick={() => nav("/subscriptions")} />
        <StatCard label="Expired Subscriptions" value={d.expired_subscriptions} icon="⌛" onClick={() => nav("/subscriptions")} />
        <StatCard label="Monthly Recurring Rev" value={inr(d.mrr)} icon="📈" accent onClick={() => nav("/payments")} />
        <StatCard label="Total Revenue" value={inr(d.revenue)} icon="💰" onClick={() => nav("/payments")} />
        <StatCard label="Pending Payments" value={d.payments_pending} icon="⏳" onClick={() => nav("/payments")} />
        <StatCard label="Failed Payments" value={d.payments_failed} icon="⚠️" onClick={() => nav("/payments")} />
        <StatCard label="Agents Online" value={d.agents_online} icon="🟢" onClick={() => nav("/agents")} />
        <StatCard label="Agents Offline" value={d.agents_unhealthy} icon="🔴" onClick={() => nav("/agents")} />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card title="Revenue · last 30 days" icon="📊" className="lg:col-span-2">
          {maxSeries <= 1 && series.every((s) => s.value === 0) ? (
            <div className="text-sm text-faint py-10 text-center">
              No revenue recorded in the last 30 days.
            </div>
          ) : (
            <AreaChart data={series} height={190} />
          )}
        </Card>
        <Card title="Devices" icon="🖥️">
          <Donut
            segments={[
              { label: "Online", value: d.devices_online, color: "var(--good)" },
              { label: "Offline", value: d.devices_offline, color: "var(--bad)" },
            ]}
          />
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card title="Payments" icon="💳">
          <Donut
            segments={[
              { label: "Paid", value: d.payments_paid, color: "var(--good)" },
              { label: "Pending", value: d.payments_pending, color: "var(--warn)" },
              { label: "Failed", value: d.payments_failed, color: "var(--bad)" },
            ]}
          />
        </Card>
        <Card title="Live Activity" icon="📡" className="lg:col-span-2"
          action={<span className="text-xs text-faint">auto-refresh 8s</span>}>
          <div className="space-y-2" style={{ maxHeight: 320, overflowY: "auto" }}>
            {live.length === 0 && (
              <div className="text-sm text-faint py-6 text-center">Waiting for agent activity…</div>
            )}
            {live.map((it, i) => (
              <div key={i} className="flex items-center justify-between rounded-xl px-3 py-2"
                style={{ background: "var(--panel-strong)" }}>
                <div className="min-w-0">
                  <div className="text-sm font-medium truncate">{it.app}</div>
                  <div className="text-xs text-faint truncate">{it.device} · {it.detail}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] text-faint">{String(it.ts).slice(11, 19)}</span>
                  <Badge color={it.type === "event" ? "warn" : it.type === "search" ? "info" : "good"}>
                    {it.type}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}