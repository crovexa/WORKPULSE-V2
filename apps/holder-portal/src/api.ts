// API client with stale-while-revalidate + graceful cold-start handling.
// Render's free tier sleeps after ~15 min idle; the first request can take ~50s.
// We serve the last good value instantly and refresh in the background, and we
// never surface a raw "Failed to fetch" - we keep cached data or show a clean
// error the UI can render with a Retry button.

const BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";
const CACHE_PREFIX = "wp_cache:";
const DEFAULT_TTL = 12_000;

let token: string | null = localStorage.getItem("wp_token");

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
    let res: Response;
    try {
      res = await fetch(BASE + path, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch (e) {
      // network / cold-start failure
      throw new Error(
        "Cannot reach the server. It may be waking up — please retry in a moment."
      );
    }
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const j = await res.json();
        detail = j.detail || detail;
      } catch {
        /* ignore */
      }
      const err = new Error(detail) as Error & { status?: number };
      err.status = res.status;
      throw err;
    }
    const ct = res.headers.get("Content-Type") || "";
    if (ct.includes("application/json")) return res.json();
    return (await res.blob()) as any;
  };

  // Ride out a Render free-tier cold start: retry network failures a few times
  // with backoff before surfacing the error. Only for idempotent GETs.
  const fetchWithRetry = async (): Promise<T> => {
    const delays = [1500, 3000, 6000, 12000];
    let lastErr: unknown;
    for (let attempt = 0; attempt <= delays.length; attempt++) {
      try {
        return await doFetch();
      } catch (e) {
        lastErr = e;
        const isNetwork = (e as Error)?.message?.startsWith("Cannot reach");
        if (!isNetwork || attempt === delays.length) throw e;
        await new Promise((r) => setTimeout(r, delays[attempt]));
      }
    }
    throw lastErr;
  };

  if (!cacheable) return doFetch();

  const cached = readCache(path);
  const fresh = cached && Date.now() - cached.t < DEFAULT_TTL;
  if (fresh) return cached!.data as T;

  const refresh = fetchWithRetry()
    .then((d) => {
      writeCache(path, d);
      return d;
    })
    .catch((e) => {
      if (cached) return cached.data as T; // keep last good value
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