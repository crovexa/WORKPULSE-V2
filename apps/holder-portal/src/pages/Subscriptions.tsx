import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, DataTable, Spinner, ErrorState, StatCard, Badge } from "../ui";

interface Sub {
  subscription_id: number; organization_id: number; plan: string; seats: number;
  status: string; start: string | null; end: string | null; entitlement_id: string;
}

export default function Subscriptions() {
  const [rows, setRows] = useState<Sub[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const load = () => {
    setLoading(true); setErr("");
    api<Sub[]>("/api/holder/subscriptions").then(setRows).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);
  const active = rows.filter((s) => s.status === "active").length;
  const expired = rows.filter((s) => s.status !== "active").length;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold">Subscription Centre</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total" value={rows.length} icon="🔄" />
        <StatCard label="Active" value={active} icon="🟢" accent />
        <StatCard label="Expired/Inactive" value={expired} icon="⌛" />
        <StatCard label="Seats (active)" value={rows.filter((s) => s.status === "active").reduce((a, s) => a + s.seats, 0)} icon="🔑" />
      </div>
      <Card>
        {loading && !rows.length ? <Spinner /> : err && !rows.length ? <ErrorState message={err} onRetry={load} /> :
          <DataTable columns={["ID", "Org", "Plan", "Seats", "Status", "Start", "End", "Entitlement"]}
            rows={rows.map((s) => [
              s.subscription_id, s.organization_id, s.plan, s.seats,
              <Badge color={s.status === "active" ? "good" : "warn"}>{s.status}</Badge>,
              String(s.start).slice(0, 10), String(s.end).slice(0, 10), s.entitlement_id,
            ])} />}
        {!loading && !rows.length && <div className="text-sm text-faint py-6 text-center">No subscriptions yet.</div>}
      </Card>
    </div>
  );
}