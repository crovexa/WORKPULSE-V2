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

export default function Dashboard() {
  const [d, setD] = useState<Dash | null>(null);
  const [orgs, setOrgs] = useState<Org[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api<Dash>("/api/holder/dashboard").then(setD).catch((e) => setErr(e.message));
    api<Org[]>("/api/holder/organizations").then(setOrgs).catch(() => {});
  }, []);

  if (err) return <div className="text-red-400">{err}</div>;
  if (!d) return <Spinner />;

  const onlinePct = d.devices ? (d.devices_online / d.devices) * 100 : 0;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Holder Dashboard</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Organizations" value={d.organizations} accent />
        <StatCard label="Admins" value={d.admins} />
        <StatCard label="Employees" value={d.employees} />
        <StatCard label="Devices Online" value={`${d.devices_online}/${d.devices}`} />
        <StatCard label="Active Subscriptions" value={d.active_subscriptions} />
        <StatCard label="Revenue (paid)" value={`₹${d.revenue}`} accent />
        <StatCard label="Unhealthy Agents" value={d.agents_unhealthy} />
        <StatCard label="Device Health" value={`${onlinePct.toFixed(0)}%`} />
      </div>

      <Card title="Device health">
        <ProgressBar percent={onlinePct} />
        <p className="text-sm text-gray-400 mt-2">
          {d.devices_online} of {d.devices} devices online right now
        </p>
      </Card>

      <Card title="Organizations">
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
    </div>
  );
}