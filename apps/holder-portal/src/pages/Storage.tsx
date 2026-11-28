import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, ProgressBar, Spinner, StatCard, Badge } from "../ui";

interface Usage {
  backend: string;
  used_bytes: number;
  quota_bytes: number;
  used_percent: number;
  warning: boolean;
  counts: Record<string, number>;
  health: string;
}

function gb(b: number) {
  return (b / 1024 / 1024 / 1024).toFixed(2) + " GB";
}

export default function Storage() {
  const [u, setU] = useState<Usage | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api<Usage>("/api/storage/usage").then(setU).catch((e) => setErr(e.message));
  }, []);
  if (err) return <div className="text-red-400">{err}</div>;
  if (!u) return <Spinner />;
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Storage</h1>
      {u.warning && (
        <div className="glass rounded-xl p-3 border-yellow-500/40 text-yellow-300">
          Storage approaching limit — plan an archive/export.
        </div>
      )}
      <div className="grid md:grid-cols-3 gap-4">
        <StatCard label="Used" value={gb(u.used_bytes)} accent />
        <StatCard label="Quota" value={gb(u.quota_bytes)} />
        <StatCard label="Health" value={<Badge color="green">{u.health}</Badge>} />
      </div>
      <Card title={`Usage ${u.used_percent}%`}>
        <ProgressBar percent={u.used_percent} />
      </Card>
      <Card title="Object counts">
        <div className="grid grid-cols-3 gap-4">
          {Object.entries(u.counts).map(([k, v]) => (
            <div key={k} className="glass rounded-xl p-4 text-center">
              <div className="text-2xl font-bold accent-text">{v}</div>
              <div className="text-xs text-gray-400 capitalize">
                {k.replace(/_/g, " ")}
              </div>
            </div>
          ))}
        </div>
      </Card>
      <Card title="Backend">
        <p className="text-sm text-gray-300">
          Storage backend: <span className="accent-text">{u.backend}</span>{" "}
          (set R2 credentials in the backend env to switch to Cloudflare R2).
        </p>
      </Card>
    </div>
  );
}