import { ReactNode } from "react";

export function Card({
  title,
  children,
  className = "",
}: {
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={`glass glass-hover rounded-2xl p-5 fade-in ${className}`}>
      {title && (
        <h3 className="text-sm font-semibold uppercase tracking-wider accent-text mb-3">
          {title}
        </h3>
      )}
      {children}
    </div>
  );
}

export function StatCard({
  label,
  value,
  accent,
}: {
  label: string;
  value: ReactNode;
  accent?: boolean;
}) {
  return (
    <div className="glass glass-hover rounded-2xl p-5 fade-in">
      <div className="text-xs uppercase tracking-wider text-gray-400">{label}</div>
      <div
        className={`text-3xl font-bold mt-2 ${
          accent ? "accent-text" : "text-white"
        }`}
      >
        {value}
      </div>
    </div>
  );
}

export function Spinner() {
  return (
    <div className="flex items-center gap-2 text-gray-300">
      <span className="sparkle text-2xl accent-text">✦</span>
      <span>Loading…</span>
    </div>
  );
}

export function ProgressBar({ percent }: { percent: number }) {
  return (
    <div className="w-full h-2.5 rounded-full bg-white/10 overflow-hidden">
      <div
        className="h-full rounded-full liquid-bar"
        style={{ width: `${Math.min(100, Math.max(2, percent))}%` }}
      />
    </div>
  );
}

export function Badge({
  children,
  color = "gray",
}: {
  children: ReactNode;
  color?: "green" | "red" | "yellow" | "gray" | "blue";
}) {
  const map: Record<string, string> = {
    green: "bg-green-500/20 text-green-300",
    red: "bg-red-500/20 text-red-300",
    yellow: "bg-yellow-500/20 text-yellow-300",
    gray: "bg-gray-500/20 text-gray-300",
    blue: "bg-blue-500/20 text-blue-300",
  };
  return (
    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${map[color]}`}>
      {children}
    </span>
  );
}

export function DataTable({
  columns,
  rows,
}: {
  columns: string[];
  rows: ReactNode[][];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-gray-400 border-b border-white/10">
            {columns.map((c) => (
              <th key={c} className="py-2 pr-4 font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="py-6 text-center text-gray-500">
                No data yet
              </td>
            </tr>
          )}
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-white/5 hover:bg-white/5">
              {r.map((cell, j) => (
                <td key={j} className="py-2 pr-4">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}