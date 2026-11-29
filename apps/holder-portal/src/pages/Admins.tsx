import { FormEvent, useEffect, useState } from "react";
import { api } from "../api";
import { Badge, Card, DataTable, Spinner, ErrorState } from "../ui";

interface Admin {
  user_id: number;
  organization_id: number | null;
  email: string;
  name: string;
  phone: string;
  role: string;
  status: string;
}

export default function Admins() {
  const [rows, setRows] = useState<Admin[] | null>(null);
  const [err, setErr] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [orgName, setOrgName] = useState("");

  const load = () => {
    setErr("");
    return api<Admin[]>("/api/holder/admins").then(setRows).catch((e) => setErr(e.message));
  };
  useEffect(() => {
    load();
  }, []);

  const createOrg = async (e: FormEvent) => {
    e.preventDefault();
    setErr("");
    try {
      await api("/api/holder/organizations", "POST", {
        name: orgName,
        admin_email: email,
        admin_password: password,
        admin_name: name,
      });
      setName("");
      setEmail("");
      setPassword("");
      setOrgName("");
      load();
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  const toggleBlock = async (a: Admin) => {
    const next = a.status === "active" ? "blocked" : "active";
    try {
      await api(`/api/holder/admins/${a.user_id}/block`, "PATCH", {
        status: next,
        reason: "holder action",
      });
      load();
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  if (err && !rows) return <ErrorState message={err} onRetry={load} />;
  if (!rows) return <Spinner />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Admin Management</h1>

      <Card title="Create organization + admin">
        <form onSubmit={createOrg} className="grid md:grid-cols-4 gap-3">
          <input required placeholder="Organization" value={orgName}
            onChange={(e) => setOrgName(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white/5 border border-white/10 outline-none" />
          <input required placeholder="Admin name" value={name}
            onChange={(e) => setName(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white/5 border border-white/10 outline-none" />
          <input required type="email" placeholder="Admin email" value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white/5 border border-white/10 outline-none" />
          <input required type="password" placeholder="Password" value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white/5 border border-white/10 outline-none" />
          <button className="btn-accent md:col-span-4 py-2 rounded-xl text-white font-semibold">
            Create
          </button>
        </form>
      </Card>

      <Card title="Registered admins">
        <DataTable
          columns={["ID", "Name", "Email", "Role", "Org", "Status", "Action"]}
          rows={rows.map((a) => [
            a.user_id,
            a.name,
            a.email,
            a.role,
            a.organization_id ?? "-",
            <Badge color={a.status === "active" ? "good" : "bad"}>{a.status}</Badge>,
            a.role === "holder" ? (
              "-"
            ) : (
              <button
                onClick={() => toggleBlock(a)}
                className="px-2 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-xs"
              >
                {a.status === "active" ? "Block" : "Unblock"}
              </button>
            ),
          ])}
        />
      </Card>
    </div>
  );
}