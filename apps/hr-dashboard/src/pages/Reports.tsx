import { useState } from "react";
import { download } from "../api";
import { Card } from "../ui";

export default function Reports() {
  const [msg, setMsg] = useState("");
  const exp = async (path: string, file: string) => {
    try {
      await download(path, file);
      setMsg("Downloaded: " + file);
    } catch (e: any) {
      setMsg("Failed: " + e.message);
    }
  };
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Reports</h1>
      <Card title="Generate activity report">
        <p className="text-sm text-gray-300 mb-3">
          PDF and Excel reports of approved application usage for your organization.
        </p>
        <div className="flex gap-3">
          <button onClick={() => exp("/api/reports/activity.pdf", "activity.pdf")}
            className="btn-accent px-5 py-2 rounded-xl text-white font-semibold">
            Download PDF
          </button>
          <button onClick={() => exp("/api/reports/activity.xlsx", "activity.xlsx")}
            className="px-5 py-2 rounded-xl bg-white/10 hover:bg-white/20">
            Download Excel
          </button>
        </div>
        {msg && <p className="text-sm accent-text mt-3">{msg}</p>}
      </Card>
      <Card title="Scheduled reports">
        <p className="text-sm text-gray-300">
          Scheduled generation (e.g. 6 PM and 12 AM) is handled by the
          reporting-worker service. Configure the schedule in the backend env.
        </p>
      </Card>
    </div>
  );
}