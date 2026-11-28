import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, Card, DataTable, Spinner } from "../ui";

interface Pay {
  payment_id: number;
  organization_id: number;
  provider: string;
  reference: string;
  amount: number;
  currency: string;
  status: string;
  created_at: string;
}

export default function Payments() {
  const [rows, setRows] = useState<Pay[] | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    api<Pay[]>("/api/payments/history")
      .then(setRows)
      .catch((e) => setErr(e.message));
  }, []);
  if (err) return <div className="text-red-400">{err}</div>;
  if (!rows) return <Spinner />;
  const total = rows.filter((r) => r.status === "paid").reduce((s, r) => s + r.amount, 0);
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Payments</h1>
      <Card title={`Total received: ₹${total}`}>
        <DataTable
          columns={["ID", "Org", "Provider", "Reference", "Amount", "Status", "Date"]}
          rows={rows.map((r) => [
            r.payment_id,
            r.organization_id,
            r.provider,
            r.reference,
            `₹${r.amount}`,
            <Badge color={r.status === "paid" ? "green" : r.status === "failed" ? "red" : "yellow"}>
              {r.status}
            </Badge>,
            new Date(r.created_at).toLocaleString(),
          ])}
        />
      </Card>
    </div>
  );
}