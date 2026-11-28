import { FormEvent, useEffect, useState } from "react";
import { api } from "../api";
import { Badge, Card, DataTable, Spinner } from "../ui";

interface Emp {
  employee_id: number;
  organization_id: number;
  name: string;
  email: string;
  team: string;
  status: string;
}

export default function Employees() {
  const [rows, setRows] = useState<Emp[] | null>(null);
  const [name, setName] = useState("");
  const [team, setTeam] = useState("");
  const [err, setErr] = useState("");
  const load = () =>
    api<Emp[]>("/api/employees").then(setRows).catch((e) => setErr(e.message));
  useEffect(() => {
    load();
  }, []);

  const add = async (e: FormEvent) => {
    e.preventDefault();
    setErr("");
    try {
      await api("/api/employees", "POST", { name, team });
      setName("");
      setTeam("");
      load();
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  if (err) return <div className="text-red-400 mb-4">{err}</div>;
  if (!rows) return <Spinner />;
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Employees & Devices</h1>
      <Card title="Add employee">
        <form onSubmit={add} className="flex gap-3">
          <input required placeholder="Name" value={name}
            onChange={(e) => setName(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white/5 border border-white/10 outline-none" />
          <input placeholder="Team" value={team}
            onChange={(e) => setTeam(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white/5 border border-white/10 outline-none" />
          <button className="btn-accent px-5 py-2 rounded-xl text-white font-semibold">
            Add
          </button>
        </form>
      </Card>
      <Card title={`Employees (${rows.length})`}>
        <DataTable
          columns={["ID", "Name", "Team", "Email", "Status"]}
          rows={rows.map((e) => [
            e.employee_id,
            e.name,
            e.team || "-",
            e.email || "-",
            <Badge color={e.status === "active" ? "green" : "red"}>{e.status}</Badge>,
          ])}
        />
      </Card>
    </div>
  );
}