import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, ProgressBar, Spinner, StatCard, Badge } from "../ui";

interface Summary {
  organization_id: number;
  devices: number;
  online: number;
  employees: number;
}
interface Device {
  device_id: number;
  identity: string;
  platform: string;
  os_name: string;
  agent_version: string;
  status: string;
  last_seen: string | null;
}

export default function Dashboard() {
  const [s, setS] = useState<Summary | null>(null);
  const [devices, setDevices] = useState<Device[]>([]);
  const [err, setErr] = useState("");
  const load = () => {
    api<Summary>("/api/activity/summary").then(setS).catch((e) => setErr(e.message));
    api<Device[]>("/api/devices").then(setDevices).catch(() => {});
  };
  useEffect(() => {
    load();
    const t = setInterval(load, 10000); // live refresh
    return () => clearInterval(t);
  }, []);
  if (err) return <div className="text-red-400">{err}</div>;
  if (!s) return <Spinner />;
  const pct = s.devices ? (s.online / s.devices) * 100 : 0;
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Live Dashboard</h1>
        <span className="text-xs text-gray-400 flex items-center gap-1">
          <span className="sparkle accent-text">✦</span> auto-refresh 10s
        </span>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <StatCard label="Employees" value={s.employees} accent />
        <StatCard label="Devices" value={s.devices} />
        <StatCard label="Online" value={s.online} />
      </div>
      <Card title={`Device health ${pct.toFixed(0)}%`}>
        <ProgressBar percent={pct} />
      </Card>
      <Card title="Devices">
        <div className="space-y-2">
          {devices.length === 0 && (
            <p className="text-gray-500 text-sm">No devices enrolled yet.</p>
          )}
          {devices.map((d) => (
            <div key={d.device_id} className="flex items-center justify-between glass rounded-xl px-4 py-2">
              <div>
                <div className="font-medium">{d.identity}</div>
                <div className="text-xs text-gray-400">
                  {d.platform} · {d.os_name} · agent {d.agent_version}
                </div>
              </div>
              <div className="text-right">
                <Badge color={d.status === "online" ? "green" : d.status === "disabled" ? "yellow" : "red"}>
                  {d.status}
                </Badge>
                <div className="text-[10px] text-gray-500 mt-1">
                  {d.last_seen ? new Date(d.last_seen).toLocaleTimeString() : "never"}
                </div>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}