import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, Card, DataTable, Spinner } from "../ui";

interface Agent {
  agent_id: string;
  organization_id: number;
  platform: string;
  version: string;
  status: string;
  last_heartbeat: string;
  diagnostic: string;
}

export default function Agents() {
  const [rows, setRows] = useState<Agent[] | null>(null);
  const [err, setErr] = useState("");
  const load = () =>
    api<Agent[]>("/api/agents/").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => {
    load();
  }, []);

  const repair = async (id: string) => {
    try {
      await api(`/api/agents/${id}/maintenance`, "POST", {
        action: "restart",
        reason: "holder requested",
      });
      load();
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  if (err) return <div className="text-red-400 mb-4">{err}</div>;
  if (!rows) return <Spinner />;
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Agent Management</h1>
      <Card title={`Connected agents (${rows.length})`}>
        <DataTable
          columns={["Agent", "Org", "Platform", "Version", "Status", "Last check-in", "Action"]}
          rows={rows.map((a) => [
            a.agent_id,
            a.organization_id,
            a.platform,
            a.version,
            <Badge color={a.status === "healthy" ? "green" : "yellow"}>{a.status}</Badge>,
            new Date(a.last_heartbeat).toLocaleString(),
            <button
              onClick={() => repair(a.agent_id)}
              className="px-2 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-xs"
            >
              Restart
            </button>,
          ])}
        />
      </Card>
      <Card title="Head Agent">
        <p className="text-sm text-gray-300">
          The Head Agent coordinates health checks and safe recovery. It runs as a
          separate worker (services/head-agent) and reports non-sensitive diagnostics
          here. Destructive actions require holder approval and are audited.
        </p>
      </Card>
    </div>
  );
}