import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, DataTable, Spinner, ErrorState, StatCard } from "../ui";

interface Audit { log_id: number; actor: string; action: string; target: string; reason: string; ts: string }

export default function Security() {
  const [rows, setRows] = useState<Audit[]>([]);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const load = () => {
    setLoading(true); setErr("");
    api<Audit[]>("/api/audit/").then(setRows).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);
  const filtered = rows.filter((r) =>
    (r.actor + r.action + r.target + r.reason).toLowerCase().includes(q.toLowerCase()));

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold">Security & Audit</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Audit Records" value={rows.length} icon="🛡️" />
        <StatCard label="Distinct Actors" value={new Set(rows.map((r) => r.actor)).size} icon="👤" />
        <StatCard label="Actions" value={new Set(rows.map((r) => r.action)).size} icon="⚡" />
      </div>
      <div>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search actor / action / target…"
          className="btn-ghost rounded-xl px-3 py-2 text-sm w-full"
          style={{ background: "var(--panel)", color: "var(--text)" }} />
      </div>
      <Card title="Tamper-evident audit trail" icon="📜">
        {loading && !rows.length ? <Spinner /> : err && !rows.length ? <ErrorState message={err} onRetry={load} /> :
          <DataTable columns={["ID", "Time", "Actor", "Action", "Target", "Reason"]}
            rows={filtered.map((r) => [
              r.log_id, String(r.ts).slice(0, 19).replace("T", " "), r.actor, r.action, r.target, r.reason || "—",
            ])} />}
        {!loading && !filtered.length && <div className="text-sm text-faint py-6 text-center">No audit records match.</div>}
      </Card>
    </div>
  );
}