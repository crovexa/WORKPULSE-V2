import { useEffect, useState } from "react";
import { api, download } from "../api";
import { Card, DataTable, Spinner, ErrorState, StatCard, Badge } from "../ui";

interface Pay {
  payment_id: number; organization_id: number; provider: string; order_id: string;
  amount: number; currency: string; status: string; plan: string; seats: number;
  reference: string; created_at: string | null; verified_at: string | null;
}

const inr = (n: number) => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });

export default function Payments() {
  const [rows, setRows] = useState<Pay[]>([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const load = () => {
    setLoading(true); setErr("");
    api<Pay[]>("/api/holder/payments").then(setRows).catch((e) => setErr(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);

  const paid = rows.filter((r) => r.status === "paid");
  const totalRev = paid.reduce((s, r) => s + r.amount, 0);
  const pending = rows.filter((r) => r.status === "pending").length;
  const failed = rows.filter((r) => r.status === "failed").length;
  const filtered = rows.filter(
    (r) =>
      (status === "all" || r.status === status) &&
      (String(r.payment_id).includes(q) || r.reference.toLowerCase().includes(q.toLowerCase()) ||
        String(r.organization_id).includes(q))
  );

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold">Finance & Payments</h1>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Revenue" value={inr(totalRev)} icon="💰" accent />
        <StatCard label="Successful" value={paid.length} icon="✅" />
        <StatCard label="Pending" value={pending} icon="⏳" />
        <StatCard label="Failed" value={failed} icon="⚠️" />
      </div>
      <div className="flex gap-2">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search ID / UTR / org…"
          className="btn-ghost rounded-xl px-3 py-2 text-sm" style={{ background: "var(--panel)", color: "var(--text)" }} />
        <select value={status} onChange={(e) => setStatus(e.target.value)}
          className="btn-ghost rounded-xl px-3 py-2 text-sm" style={{ background: "var(--panel)", color: "var(--text)" }}>
          <option value="all">All statuses</option>
          <option value="paid">Paid</option>
          <option value="pending">Pending</option>
          <option value="failed">Failed</option>
        </select>
      </div>
      <Card>
        {loading && !rows.length ? <Spinner /> : err && !rows.length ? <ErrorState message={err} onRetry={load} /> :
          <DataTable columns={["ID", "Org", "Plan", "Seats", "Amount", "Provider", "UTR / Ref", "Status", "Date", "Bill"]}
            rows={filtered.map((r) => [
              r.payment_id, r.organization_id, r.plan, r.seats, inr(r.amount), r.provider,
              r.reference || r.order_id,
              <Badge color={r.status === "paid" ? "good" : r.status === "failed" ? "bad" : "warn"}>{r.status}</Badge>,
              String(r.created_at).slice(0, 10),
              r.status === "paid" ? (
                <button className="accent-text text-xs underline"
                  onClick={() => download(`/api/payments/bill/${r.payment_id}`, `bill_${r.payment_id}.pdf`)}>
                  Download
                </button>
              ) : "—",
            ])} />}
        {!loading && !filtered.length && <div className="text-sm text-faint py-6 text-center">No transactions match.</div>}
      </Card>
    </div>
  );
}