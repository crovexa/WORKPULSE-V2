import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, DataTable, Spinner, ErrorState, StatCard } from "../ui";

interface Emp { employee_id: number; organization_id: number; name: string; email: string; team: string }

export default function Employees() {
  const [rows, setRows] = useState<Emp[]>([]);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const load = () => {
    setLoading(true); setErr("");
    api<Emp[]>("/api/holder/employees").then(setRows).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);
  const filtered = rows.filter((e) => (e.name + e.email + e.team).toLowerCase().includes(q.toLowerCase()));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h1 className="text-2xl font-extrabold">Employees & Licenses</h1>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search…"
          className="btn-ghost rounded-xl px-3 py-2 text-sm" style={{ background: "var(--panel)", color: "var(--text)" }} />
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Employees" value={rows.length} icon="🔑" accent />
        <StatCard label="Organizations" value={new Set(rows.map((r) => r.organization_id)).size} icon="🏢" />
      </div>
      <Card>
        {loading && !rows.length ? <Spinner /> : err && !rows.length ? <ErrorState message={err} onRetry={load} /> :
          <DataTable columns={["ID", "Name", "Email", "Team", "Org"]}
            rows={filtered.map((e) => [e.employee_id, e.name, e.email, e.team || "—", e.organization_id])} />}
        {!loading && !filtered.length && <div className="text-sm text-faint py-6 text-center">No employees yet.</div>}
      </Card>
    </div>
  );
}