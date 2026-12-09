const TOKEN_KEY = "cs360_token";

export type Role = "admin" | "operations" | "origin" | "customs" | "driver" | "warehouse" | "delivery";
export interface Me { id: string; username: string; first_name: string; role: Role }

export const auth = {
  get token() { try { return localStorage.getItem(TOKEN_KEY); } catch { return null; } },
  set(t: string | null) { try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ } },
};

export class ApiError extends Error { constructor(public status: number, public data: unknown) { super(String(status)); } }

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.body); }
  const res = await fetch(`/api${path}`, { method: opts.method ?? (body ? "POST" : "GET"), headers, body });
  if (res.status === 401) { auth.set(null); location.href = "/login"; }
  const data = res.headers.get("content-type")?.includes("json") ? await res.json() : null;
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

export const list = async <T = any>(path: string): Promise<T[]> => {
  const d = await api<any>(path);
  return Array.isArray(d) ? d : d.results;
};

export function errText(e: unknown): string {
  if (e instanceof ApiError) {
    const d: any = e.data;
    if (!d) return `Error ${e.status}`;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) return d.join(", ");
    return d.detail ?? Object.entries(d).map(([k, v]) => `${k}: ${v}`).join("; ");
  }
  return String(e);
}

export async function login(username: string, password: string) {
  const r = await api<{ access: string }>("/auth/token/", { body: { username, password } });
  auth.set(r.access);
}
