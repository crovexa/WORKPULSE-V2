import { ReactNode } from "react";

export function Card({
  title,
  icon,
  action,
  children,
  className = "",
}: {
  title?: string;
  icon?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={`card glass-hover p-5 fade-in ${className}`}>
      {(title || action) && (
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold tracking-wide flex items-center gap-2" style={{ color: "var(--text)" }}>
            {icon && <span className="accent-text">{icon}</span>}
            {title}
          </h3>
          {action}
        </div>
      )}
      {children}
    </div>
  );
}

export function StatCard({
  label,
  value,
  icon,
  accent,
  onClick,
}: {
  label: string;
  value: ReactNode;
  icon?: ReactNode;
  accent?: boolean;
  onClick?: () => void;
}) {
  return (
    <div
      className="card stat-card glass-hover p-5 fade-in cursor-pointer"
      onClick={onClick}
      style={{ cursor: onClick ? "pointer" : "default" }}
    >
      <div className="flex items-center justify-between">
        <div className="text-xs uppercase tracking-wider text-dim">{label}</div>
        {icon && <div className="text-lg accent-text opacity-80">{icon}</div>}
      </div>
      <div className="stat-value mt-2" style={{ color: accent ? "var(--accent2)" : "var(--text)" }}>
        {value}
      </div>
    </div>
  );
}

export function Spinner() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16">
      <div className="spinner" />
      <div className="text-sm text-dim">Loading your command centre…</div>
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skeleton ${className}`} />;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card p-8 flex flex-col items-center gap-3 text-center fade-in">
      <div className="text-3xl">⚠️</div>
      <div className="font-semibold" style={{ color: "var(--bad)" }}>Couldn't load data</div>
      <div className="text-sm text-dim max-w-md">{message}</div>
      {onRetry && (
        <button onClick={onRetry} className="btn-accent px-4 py-2 rounded-xl text-sm mt-1">
          Retry
        </button>
      )}
      <div className="text-xs text-faint mt-1">
        The server may be waking up (free tier). Wait a moment and retry.
      </div>
    </div>
  );
}

export function ProgressBar({ percent }: { percent: number }) {
  const p = Math.min(100, Math.max(2, percent));
  return (
    <div className="w-full h-2.5 rounded-full overflow-hidden" style={{ background: "var(--panel-strong)" }}>
      <div
        className="h-full rounded-full"
        style={{ width: `${p}%`, background: "linear-gradient(90deg, var(--accent), var(--accent2))", boxShadow: "0 0 12px var(--neon)" }}
      />
    </div>
  );
}

export function Badge({
  children,
  color = "info",
}: {
  children: ReactNode;
  color?: "good" | "bad" | "warn" | "info";
}) {
  const map: Record<string, string> = {
    good: "pill-good",
    bad: "pill-bad",
    warn: "pill-warn",
    info: "pill-info",
  };
  return <span className={`pill ${map[color]}`}>{children}</span>;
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
      <table className="data-table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="text-center text-faint" style={{ padding: "28px 0" }}>
                No data yet
              </td>
            </tr>
          )}
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((cell, j) => (
                <td key={j}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Lightweight SVG line/area chart (no external deps).
export function AreaChart({
  data,
  height = 160,
}: {
  data: { label: string; value: number }[];
  height?: number;
}) {
  if (!data.length) return <div className="text-sm text-faint py-8 text-center">No data</div>;
  const w = 600;
  const h = height;
  const pad = 8;
  const max = Math.max(1, ...data.map((d) => d.value));
  const step = (w - pad * 2) / Math.max(1, data.length - 1);
  const pts = data.map((d, i) => {
    const x = pad + i * step;
    const y = h - pad - (d.value / max) * (h - pad * 2);
    return [x, y];
  });
  const line = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const area = `${line} L${pts[pts.length - 1][0].toFixed(1)},${h - pad} L${pts[0][0].toFixed(1)},${h - pad} Z`;
  const gid = "g" + Math.random().toString(36).slice(2, 7);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full" style={{ height }} preserveAspectRatio="none">
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--accent2)" stopOpacity="0.35" />
          <stop offset="100%" stopColor="var(--accent2)" stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={area} fill={`url(#${gid})`} />
      <path d={line} fill="none" stroke="var(--accent2)" strokeWidth={2.5} strokeLinejoin="round" strokeLinecap="round" />
      {pts.map((p, i) => (
        <circle key={i} cx={p[0]} cy={p[1]} r={2.5} fill="var(--accent2)" />
      ))}
    </svg>
  );
}

// Simple donut for distributions.
export function Donut({
  segments,
  size = 150,
}: {
  segments: { label: string; value: number; color: string }[];
  size?: number;
}) {
  const total = segments.reduce((a, s) => a + s.value, 0) || 1;
  const r = size / 2 - 14;
  const c = 2 * Math.PI * r;
  let offset = 0;
  return (
    <div className="flex items-center gap-5">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
          {segments.map((s, i) => {
            const frac = s.value / total;
            const dash = frac * c;
            const el = (
              <circle
                key={i}
                cx={size / 2}
                cy={size / 2}
                r={r}
                fill="none"
                stroke={s.color}
                strokeWidth={16}
                strokeDasharray={`${dash} ${c - dash}`}
                strokeDashoffset={-offset}
              />
            );
            offset += dash;
            return el;
          })}
        </g>
        <text x="50%" y="50%" textAnchor="middle" dominantBaseline="central"
          style={{ fill: "var(--text)", fontSize: 20, fontWeight: 800 }}>
          {total}
        </text>
      </svg>
      <div className="space-y-2">
        {segments.map((s, i) => (
          <div key={i} className="flex items-center gap-2 text-sm">
            <span style={{ width: 10, height: 10, borderRadius: 3, background: s.color, display: "inline-block" }} />
            <span className="text-dim">{s.label}</span>
            <span className="font-semibold ml-auto">{s.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}