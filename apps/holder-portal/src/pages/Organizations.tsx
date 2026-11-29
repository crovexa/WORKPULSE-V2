import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, DataTable, Badge, Spinner, ErrorState } from "../ui";

interface Org {
  organization_id: number;
  name: string;
  status: string;
  plan: string;
  seat_limit: number;
  created_at: string;
}

export default function Organizations() {
  const [rows, setRows] = useState<Org[]>([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const load = () => {
    setLoading(true);
    setErr("");
    api<Org[]>("/api/holder/organizations")
      .then(setRows)
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, []);

  const filtered = rows.filter(
    (o) =>
      (status === "all" || o.status === status) &&
      (o.name.toLowerCase().includes(q.toLowerCase()) ||
        String(o.organization_id).includes(q))
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h1 className="text-2xl font-extrabold">Organizations</h1>
        <div className="flex gap-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search name or ID…"
            className="btn-ghost rounded-xl px-3 py-2 text-sm"
            style={{ background: "var(--panel)", color: "var(--text)" }}
          />
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="btn-ghost rounded-xl px-3 py-2 text-sm"
            style={{ background: "var(--panel)", color: "var(--text)" }}
          >
            <option value="all">All statuses</option>
            <option value="active">Active</option>
            <option value="suspended">Suspended</option>
          </select>
        </div>
      </div>

      <Card>
        {loading && !rows.length ? (
          <Spinner />
        ) : err && !rows.length ? (
          <ErrorState message={err} onRetry={load} />
        ) : (
          <DataTable
            columns={["ID", "Company", "Plan", "Seats", "Status", "Registered"]}
            rows={filtered.map((o) => [
              o.organization_id,
              <span className="font-medium">{o.name}</span>,
              o.plan,
              o.seat_limit,
              <Badge color={o.status === "active" ? "good" : "bad"}>{o.status}</Badge>,
              String(o.created_at).slice(0, 10),
            ])}
          />
        )}
        {!loading && filtered.length === 0 && (
          <div className="text-sm text-faint py-6 text-center">No organizations match.</div>
        )}
      </Card>
    </div>
  );
}