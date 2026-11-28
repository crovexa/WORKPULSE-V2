import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, DataTable, ProgressBar, Spinner, StatCard, Badge } from "../ui";

interface Dash {
  organizations: number;
  admins: number;
  employees: number;
  devices: number;
  devices_online: number;
  active_subscriptions: number;
  revenue: number;
  agents_unhealthy: number;
}
interface Org {
  organization_id: number;
  name: string;
  status: string;
  plan: string;
  seat_limit: number;
}
interface Audit {
  log_id: number;
  actor: string;
  action: string;
  target: string;
  ts: string;
}

export default function Dashboard() {
  const [d, setD] = useState<Dash | null>(null);
  const [orgs, setOrgs] = useState<Org[]>([]);
  const [audit, setAudit] = useState<Audit[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api<Dash>("/api/holder/dashboard").then(setD).catch((e) => setErr(e.message));
    api<Org[]>("/api/holder/organizations").then(setOrgs).catch(() => {});
    api<Audit[]>("/api/audit/").then((a) => setAudit(a.slice(0, 6))).catch(() => {});
  }, []);

  if (err) return <div className="text-red-400">{err}</div>;
  if (!d) return <Spinner />;

  const onlinePct = d.devices ? (d.devices_online / d.devices) * 100 : 0;
  const healthPct = d.devices
    ? Math.round(((d.devices - d.agents_unhealthy) / d.devices) * 100)
    : 100;

  const stats = [
    { label: "Organizations", value: d.organizations, accent: true },
    { label: "Admins", value: d.admins },
    { label: "Employees", value: d.employees },
    { label: "Devices Online", value: `${d.devices_online}/${d.devices}` },
    { label: "Active Subscriptions", value: d.active_subscriptions },
    { label: "Revenue (paid)", value: `₹${d.revenue}`, accent: true },
    { label: "Unhealthy Agents", value: d.agents_unhealthy },
    { label: "Agent Health", value: `${healthPct}%` },
  ];

  return (
    <div className="space-y-6">
      {/* hero header */}
      <div className="glass rounded-2xl p-6 flex items-center gap-4 fade-in">
        <img src="/workpulse_logo.png" className="w-14 h-14 rounded-2xl" alt="logo" />
        <div>
          <h1 className="text-2xl font-bold accent-text leading-tight">
            WorkPulse Control Center
          </h1>
          <p className="text-sm text-gray-400">
            Monitor. Understand. Govern. — your workforce, at a glance.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {stats.map((s) => (
          <StatCard key={s.label} label={s.label} value={s.value} accent={s.accent} />
        ))}
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        <Card title="Device health">
          <ProgressBar percent={onlinePct} />
          <p className="text-sm text-gray-400 mt-2">
            {d.devices_online} of {d.devices} devices online right now
          </p>
        </Card>
        <Card title="Agent health">
          <ProgressBar percent={healthPct} />
          <p className="text-sm text-gray-400 mt-2">
            {d.agents_unhealthy === 0
              ? "All agents healthy"
              : `${d.agents_unhealthy} agent(s) need attention`}
          </p>
        </Card>
      </div>

      <div className="grid md:grid-cols-3 gap-4">
        <Card title="Organizations" className="md:col-span-2">
          <DataTable
            columns={["ID", "Name", "Plan", "Seats", "Status"]}
            rows={orgs.map((o) => [
              o.organization_id,
              o.name,
              o.plan,
              o.seat_limit,
              <Badge color={o.status === "active" ? "green" : "red"}>{o.status}</Badge>,
            ])}
          />
        </Card>
        <Card title="Recent activity">
          <div className="space-y-2 text-sm">
            {audit.length === 0 && (
              <p className="text-gray-500">No admin actions yet.</p>
            )}
            {audit.map((a) => (
              <div key={a.log_id} className="flex items-start gap-2">
                <span className="sparkle accent-text mt-0.5">✦</span>
                <div>
                  <div className="text-gray-200">{a.action}</div>
                  <div className="text-xs text-gray-500">
                    {a.actor} · {new Date(a.ts).toLocaleTimeString()}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}