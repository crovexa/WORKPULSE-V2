const BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

let token: string | null = localStorage.getItem("wp_token");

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