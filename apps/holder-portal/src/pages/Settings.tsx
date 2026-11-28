import { useState } from "react";
import { useTheme } from "../theme";
import { api, download } from "../api";
import { Card } from "../ui";

export default function Settings() {
  const { theme, setTheme } = useTheme();
  const [msg, setMsg] = useState("");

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

      <Card title="Maintenance mode">
        <p className="text-sm text-gray-300">
          Maintenance state, scope, time window and audit log are managed by the
          backend (holder-only). Toggle via the API; the employee/admin clients show
          the maintenance notice when active.
        </p>
        <button
          onClick={async () => {
            try {
              await api("/api/holder/maintenance", "POST", { enabled: true });
              setMsg("Maintenance enabled (audited)");
            } catch (e: any) {
              setMsg("Maintenance: " + e.message);
            }
          }}
          className="mt-3 px-4 py-2 rounded-xl bg-yellow-500/20 text-yellow-300 hover:bg-yellow-500/30"
        >
          Enable maintenance
        </button>
      </Card>
    </div>
  );
}