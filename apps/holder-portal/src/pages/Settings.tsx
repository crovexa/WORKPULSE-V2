import { useEffect, useState } from "react";
import { useTheme } from "../theme";
import { api, download } from "../api";
import { Card } from "../ui";

interface Maint {
  enabled: boolean;
  scope: string;
  window: string;
}

export default function Settings() {
  const { theme, setTheme } = useTheme();
  const [msg, setMsg] = useState("");
  const [maint, setMaint] = useState<Maint>({ enabled: false, scope: "", window: "" });
  const [busy, setBusy] = useState(false);

  const loadMaint = () =>
    api<Maint>("/api/holder/maintenance").then(setMaint).catch(() => {});
  useEffect(() => {
    loadMaint();
  }, []);

  const toggleMaint = async () => {
    setBusy(true);
    setMsg("");
    try {
      const next = !maint.enabled;
      await api("/api/holder/maintenance", "POST", {
        enabled: next,
        scope: maint.scope || "all",
        window: maint.window,
      });
      await loadMaint();
      setMsg(next ? "Maintenance mode ENABLED (audited)" : "Maintenance mode DISABLED");
    } catch (e: any) {
      setMsg("Failed: " + e.message);
    } finally {
      setBusy(false);
    }
  };

  const exp = async (path: string, file: string) => {
    try {
      await download(path, file);
      setMsg("Export downloaded: " + file);
    } catch (e: any) {
      setMsg("Export failed: " + e.message);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Settings</h1>

      <Card title="Appearance">
        <div className="flex gap-3">
          <button
            onClick={() => setTheme("dark")}
            className={`px-4 py-2 rounded-xl ${
              theme === "dark" ? "btn-accent text-white" : "bg-white/10"
            }`}
          >
            Dark (Blue/Black)
          </button>
          <button
            onClick={() => setTheme("vampire")}
            className={`px-4 py-2 rounded-xl ${
              theme === "vampire" ? "btn-accent text-white" : "bg-white/10"
            }`}
          >
            Vampire (Red/Black Neon)
          </button>
        </div>
      </Card>

      <Card title="Maintenance mode">
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span
                className={`inline-block w-3 h-3 rounded-full ${
                  maint.enabled ? "bg-yellow-400 animate-pulse" : "bg-green-400"
                }`}
              />
              <span className="font-semibold">
                {maint.enabled ? "MAINTENANCE ON" : "System Normal"}
              </span>
            </div>
            <p className="text-sm text-gray-400 mt-1">
              {maint.enabled
                ? `Scope: ${maint.scope || "all"}${maint.window ? " · " + maint.window : ""}. Admins/employees see a maintenance notice.`
                : "Platform is fully operational. Enable to show a maintenance notice."}
            </p>
          </div>
          <button
            onClick={toggleMaint}
            disabled={busy}
            className={`px-5 py-2.5 rounded-xl font-semibold text-white transition ${
              maint.enabled
                ? "bg-green-500/30 hover:bg-green-500/40"
                : "bg-yellow-500/30 hover:bg-yellow-500/40"
            } disabled:opacity-50`}
          >
            {busy ? "..." : maint.enabled ? "Disable" : "Enable"}
          </button>
        </div>
      </Card>

      <Card title="Data export (permitted reports)">
        <div className="flex flex-wrap gap-3">
          <button onClick={() => exp("/api/reports/activity.pdf", "activity.pdf")}
            className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/20">
            Activity PDF
          </button>
          <button onClick={() => exp("/api/reports/activity.xlsx", "activity.xlsx")}
            className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/20">
            Activity Excel
          </button>
        </div>
        {msg && <p className="text-sm accent-text mt-3">{msg}</p>}
      </Card>
    </div>
  );
}