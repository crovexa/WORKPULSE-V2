import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, DataTable, Spinner, ErrorState, StatCard, Badge, ProgressBar } from "../ui";

interface Agent {
  agent_id: string;
  organization_id: number;
  platform: string;
  version: string;
  status: string;
  last_heartbeat: string;
  diagnostic: string;
}

export default function Infrastructure() {
  const [rows, setRows] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const load = () => {
    setLoading(true); setErr("");
    api<Agent[]>("/api/agents").then(setRows).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, []);

  const online = rows.filter((r) => r.status === "online" || r.status === "healthy").length;
  const pct = rows.length ? Math.round((online / rows.length) * 100) : 0;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold">Infrastructure</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Agents" value={rows.length} icon="🛰️" />
        <StatCard label="Online" value={online} icon="🟢" accent />
        <StatCard label="Offline" value={rows.length - online} icon="🔴" />
        <StatCard label="Health" value={`${pct}%`} icon="❤️" />
      </div>
      <Card title="Fleet health" icon="📶">
        <ProgressBar percent={pct} />
        <div className="text-xs text-faint mt-2">{online} of {rows.length} agents reporting</div>
      </Card>
      <Card title="Registered devices" icon="🖥️" action={<span className="text-xs text-faint">refresh 15s</span>}>
        {loading && !rows.length ? <Spinner /> : err && !rows.length ? <ErrorState message={err} onRetry={load} /> :
          <DataTable columns={["Agent ID", "Org", "Platform", "Status", "Version", "Last Heartbeat"]}
            rows={rows.map((r) => [
              r.agent_id, r.organization_id, r.platform,
              <Badge color={r.status === "online" || r.status === "healthy" ? "good" : "bad"}>{r.status}</Badge>,
              r.version || "—", String(r.last_heartbeat).slice(0, 19).replace("T", " "),
            ])} />}
      </Card>
    </div>
  );
}