import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, DataTable, Spinner, ErrorState, StatCard, Badge } from "../ui";

interface Release {
  release_id: number; platform: string; version: string; notes: string;
  object_key: string; size: number; sha256: string; staged: boolean;
  created_at: string;
}
interface Maint { enabled: boolean; scope: string; window: string }

export default function Updates() {
  const [rows, setRows] = useState<Release[]>([]);
  const [maint, setMaint] = useState<Maint | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    setLoading(true); setErr("");
    api<Release[]>("/api/releases/")
      .then(setRows)
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
    api<Maint>("/api/holder/maintenance").then(setMaint).catch(() => {});
  };
  useEffect(load, []);

  const toggleMaint = async () => {
    if (!maint) return;
    setBusy(true);
    try {
      await api("/api/holder/maintenance", "POST", {
        enabled: !maint.enabled,
        scope: maint.scope || "all",
        window: maint.window || "",
      });
      setMaint({ ...maint, enabled: !maint.enabled });
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold">Update Centre</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Releases" value={rows.length} icon="⬆️" />
        <StatCard label="Staged" value={rows.filter((r) => r.staged).length} icon="📦" />
        <StatCard label="Platforms" value={new Set(rows.map((r) => r.platform)).size} icon="🖥️" />
        <StatCard label="Maintenance" value={maint?.enabled ? "ON" : "OFF"} icon="🛠️" accent={!!maint?.enabled} />
      </div>

      <Card title="Maintenance mode" icon="🛠️"
        action={
          <button onClick={toggleMaint} disabled={busy || !maint}
            className="btn-accent px-4 py-2 rounded-xl text-sm"
            style={{ opacity: busy || !maint ? 0.6 : 1 }}>
            {maint?.enabled ? "Disable" : "Enable"}
          </button>
        }>
        <div className="text-sm text-dim">
          Status: <Badge color={maint?.enabled ? "warn" : "good"}>{maint?.enabled ? "enabled" : "disabled"}</Badge>
          {maint && (maint.scope || maint.window) && (
            <span className="ml-3">scope: {maint.scope || "all"} · window: {maint.window || "—"}</span>
          )}
        </div>
        <div className="text-xs text-faint mt-2">
          Agents and admins see a consistent maintenance state. Toggling is audited.
        </div>
      </Card>

      <Card title="Published agent releases" icon="📦">
        {loading && !rows.length ? <Spinner /> : err && !rows.length ? <ErrorState message={err} onRetry={load} /> :
          <DataTable columns={["ID", "Platform", "Version", "Size", "Staged", "SHA-256", "Published"]}
            rows={rows.map((r) => [
              r.release_id, r.platform,
              <span className="font-semibold accent-text">{r.version}</span>,
              r.size ? `${(r.size / 1024).toFixed(0)} KB` : "—",
              <Badge color={r.staged ? "warn" : "good"}>{r.staged ? "staged" : "live"}</Badge>,
              <code className="text-xs">{r.sha256 ? r.sha256.slice(0, 16) + "…" : "—"}</code>,
              String(r.created_at).slice(0, 10),
            ])} />}
        {!loading && !rows.length && <div className="text-sm text-faint py-6 text-center">No releases published yet.</div>}
      </Card>
    </div>
  );
}