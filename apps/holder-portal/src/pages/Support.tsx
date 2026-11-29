import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, Spinner, ErrorState, Badge } from "../ui";

interface Maint { enabled: boolean; scope: string; window: string }

export default function Support() {
  const [maint, setMaint] = useState<Maint | null>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const load = () => {
    setLoading(true); setErr("");
    api<Maint>("/api/holder/maintenance").then(setMaint).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold">Support Centre</h1>
      {loading ? <Spinner /> : err ? <ErrorState message={err} onRetry={load} /> : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card title="Platform status" icon="🟢">
            <div className="flex items-center gap-3 mb-2">
              <Badge color={maint?.enabled ? "warn" : "good"}>{maint?.enabled ? "maintenance" : "operational"}</Badge>
            </div>
            <div className="text-sm text-dim">
              {maint?.enabled
                ? `Maintenance ${maint.scope || "all"}${maint.window ? " · " + maint.window : ""}`
                : "All systems normal."}
            </div>
          </Card>
          <Card title="Need help?" icon="🎫">
            <ul className="text-sm text-dim space-y-2">
              <li>• Purchase & licensing — via the WorkPulse Telegram bot</li>
              <li>• Agent issues — auto self-heal via the mesh; see Infrastructure</li>
              <li>• Billing — see Finance & Payments for invoices & UTRs</li>
            </ul>
            <div className="text-xs text-faint mt-3">
              A full ticketing desk will appear here once the support backend is online.
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}