const BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

let token: string | null = localStorage.getItem("wp_token");

const CACHE_PREFIX = "wp_cache:";
const DEFAULT_TTL = 12_000;
type CacheEntry = { t: number; data: unknown };
const mem = new Map<string, CacheEntry>();

function readCache(key: string): CacheEntry | null {
  const m = mem.get(key);
  if (m) return m;
  try {
    const raw = localStorage.getItem(CACHE_PREFIX + key);
    if (raw) {
      const e = JSON.parse(raw) as CacheEntry;
      mem.set(key, e);
      return e;
    }
  } catch {
    /* ignore */
  }
  return null;
}
function writeCache(key: string, data: unknown) {
  const e: CacheEntry = { t: Date.now(), data };
  mem.set(key, e);
  try {
    localStorage.setItem(CACHE_PREFIX + key, JSON.stringify(e));
  } catch {
    /* ignore */
  }
}

export function setToken(t: string | null) {
  token = t;
  if (t) localStorage.setItem("wp_token", t);
  else localStorage.removeItem("wp_token");
}

export function getToken() {
  return token;
}

export async function api<T = any>(
  path: string,
  method = "GET",
  body?: any
): Promise<T> {
  const cacheable = (method || "GET").toUpperCase() === "GET" && body === undefined;

  const doFetch = async (): Promise<T> => {
    const headers: Record<string, string> = {};
    if (token) headers["Authorization"] = "Bearer " + token;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const res = await fetch(BASE + path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const j = await res.json();
        detail = j.detail || detail;
      } catch {
        /* ignore */
      }
      throw new Error(detail);
    }
    const ct = res.headers.get("Content-Type") || "";
    if (ct.includes("application/json")) return res.json();
    return (await res.blob()) as any;
  };

  if (!cacheable) return doFetch();

  const cached = readCache(path);
  const fresh = cached && Date.now() - cached.t < DEFAULT_TTL;
  if (fresh) return cached!.data as T;

  const refresh = doFetch()
    .then((d) => {
      writeCache(path, d);
      return d;
    })
    .catch((e) => {
      if (cached) return cached.data as T;
      throw e;
    });

  if (cached) return cached.data as T;
  return refresh;
}

export async function login(email: string, password: string, mfa_code = "") {
  const r = await api<{ access_token: string; role: string }>(
    "/api/auth/login",
    "POST",
    { email, password, mfa_code }
  );
  setToken(r.access_token);
  return r;
}

export function logout() {
  setToken(null);
}

export async function download(path: string, filename: string) {
  const blob = await api<Blob>(path);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}