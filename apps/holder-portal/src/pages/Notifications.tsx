import { useEffect, useState } from "react";
import { api } from "../api";
import { Card, Spinner, ErrorState, StatCard, Badge } from "../ui";

interface Pay {
  payment_id: number; organization_id: number; amount: number;
  currency: string; status: string; reference: string; created_at: string;
}

const inr = (n: number, c = "INR") =>
  (c === "INR" ? "₹" : "") + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });

export default function Notifications() {
  const [rows, setRows] = useState<Pay[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const load = () => {
    setLoading(true); setErr("");
    api<Pay[]>("/api/holder/payments").then(setRows).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);

  const pending = rows.filter((r) => r.status === "pending");
  const failed = rows.filter((r) => r.status === "failed");
  const alerts = [...failed, ...pending];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold">Notifications</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Alerts" value={alerts.length} icon="🔔" accent={alerts.length > 0} />
        <StatCard label="Pending Payments" value={pending.length} icon="⏳" />
        <StatCard label="Failed Payments" value={failed.length} icon="⚠️" />
      </div>
      <Card title="Action required" icon="📌">
        {loading ? <Spinner /> : err ? <ErrorState message={err} onRetry={load} /> : (
          <div className="space-y-2">
            {alerts.length === 0 && (
              <div className="text-sm text-faint py-6 text-center">You're all caught up.</div>
            )}
            {alerts.map((r) => (
              <div key={r.payment_id} className="flex items-center justify-between rounded-xl px-3 py-2"
                style={{ background: "var(--panel-strong)" }}>
                <div>
                  <div className="text-sm font-medium">
                    {r.status === "failed" ? "Payment failed" : "Payment awaiting confirmation"}
                  </div>
                  <div className="text-xs text-faint">
                    #{r.payment_id} · org {r.organization_id} · {r.reference || "—"}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-semibold">{inr(r.amount, r.currency)}</span>
                  <Badge color={r.status === "failed" ? "bad" : "warn"}>{r.status}</Badge>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}