// API client with stale-while-revalidate caching.
// TiDB-backed endpoints can take seconds on a cold request. We serve the last
// good value immediately (no blank screen, no spinner lag) and refresh in the
// background. Failed refreshes keep the cached value instead of throwing
// "Failed to fetch" at the user.

const BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";
const TOKEN_KEY = "wp_token";
const CACHE_PREFIX = "wp_cache:";
const DEFAULT_TTL = 15_000;

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t: string) {
  localStorage.setItem(TOKEN_KEY, t);
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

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
    /* ignore corrupt cache */
  }
  return null;
}

function writeCache(key: string, data: unknown) {
  const e: CacheEntry = { t: Date.now(), data };
  mem.set(key, e);
  try {
    localStorage.setItem(CACHE_PREFIX + key, JSON.stringify(e));
  } catch {
    /* quota / unavailable - memory cache still works */
  }
}

export function invalidate(prefix: string) {
  for (const k of [...mem.keys()]) {
    if (k.startsWith(prefix)) mem.delete(k);
  }
  try {
    const rm: string[] = [];
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.startsWith(CACHE_PREFIX + prefix)) rm.push(key);
    }
    rm.forEach((k) => localStorage.removeItem(k));
  } catch {
    /* ignore */
  }
}

export async function api<T>(
  path: string,
  opts: RequestInit & { cacheTTL?: number; noCache?: boolean } = {},
): Promise<T> {
  const { cacheTTL = DEFAULT_TTL, noCache, ...rest } = opts;
  const method = (rest.method || "GET").toUpperCase();
  const cacheable = method === "GET" && !noCache;

  const doFetch = async (): Promise<T> => {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(rest.headers as Record<string, string>),
    };
    const tok = getToken();
    if (tok) headers.Authorization = `Bearer ${tok}`;
    const res = await fetch(`${BASE}${path}`, { ...rest, headers });
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const j = await res.json();
        detail = j.detail || detail;
      } catch {
        /* non-json error */
      }
      const err = new Error(detail) as Error & { status?: number };
      err.status = res.status;
      throw err;
    }
    const ct = res.headers.get("content-type") || "";
    return (ct.includes("application/json") ? await res.json() : (await res.blob())) as T;
  };

  if (!cacheable) return doFetch();

  const cached = readCache(path);
  const fresh = cached && Date.now() - cached.t < cacheTTL;

  if (fresh) {
    // Already fresh: return immediately, skip network entirely.
    return cached!.data as T;
  }

  // Stale or empty: kick off refresh but don't block forever.
  const refresh = doFetch()
    .then((data) => {
      writeCache(path, data);
      return data;
    })
    .catch((e) => {
      if (cached) return cached.data as T; // keep last good value
      throw e;
    });

  if (cached) {
    // Serve stale instantly; caller gets cached value now.
    return cached.data as T;
  }
  return refresh;
}