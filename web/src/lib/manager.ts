/**
 * Client manager client (WEB-1). The web console never starts a Minecraft
 * process itself; it asks the manager for a client and keeps only the token
 * gate of the browser API. `AIBRAIN_MANAGER_URL` is the manager as seen from
 * the web container, `AIBRAIN_MANAGER_TOKEN` its bearer token.
 */
export type ManagerState = {
  inGame?: boolean;
  name?: string;
  pos?: [number, number, number];
  health?: number;
  food?: number;
  dimension?: string;
  onGround?: boolean;
  path?: number;
  detail?: string;
};

export type ManagerClient = {
  id: string;
  server: string;
  username: string;
  port: number;
  pid: number | null;
  status: "starting" | "connecting" | "online" | "disconnected" | "failed" | "stopping" | "stopped";
  error: string | null;
  errorCode: string | null;
  createdAt: string;
  onlineAt: string | null;
  stoppedAt: string | null;
  lastSeen: string | null;
  kicks: number;
  label: string | null;
  lastState: ManagerState | null;
};

export class ManagerError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, status: number, detail?: string) {
    super(detail ?? code);
    this.code = code;
    this.status = status;
  }
}

export type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

export function managerConfig(): { url: string; token: string } {
  return {
    url: (process.env.AIBRAIN_MANAGER_URL ?? "http://127.0.0.1:18790").replace(/\/$/, ""),
    token: process.env.AIBRAIN_MANAGER_TOKEN ?? "",
  };
}

/**
 * One call against the manager. Fails closed: without `AIBRAIN_MANAGER_TOKEN`
 * the console reports `manager_not_configured` instead of trying an
 * unauthenticated request. A manager error keeps its code/status so the UI can
 * show the German text for it.
 */
export async function managerFetch<T = unknown>(
  path: string,
  init: RequestInit = {},
  fetchImpl: FetchLike = fetch,
): Promise<T> {
  const { url, token } = managerConfig();
  if (!token) {
    throw new ManagerError("manager_not_configured", 503, "AIBRAIN_MANAGER_TOKEN fehlt.");
  }
  let response: Response;
  try {
    response = await fetchImpl(`${url}${path}`, {
      ...init,
      headers: {
        authorization: `Bearer ${token}`,
        ...(init.body ? { "content-type": "application/json" } : {}),
        ...(init.headers ?? {}),
      },
      signal: AbortSignal.timeout(20_000),
      cache: "no-store",
    });
  } catch (error) {
    throw new ManagerError("manager_unreachable", 502, error instanceof Error ? error.message : String(error));
  }
  const text = await response.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = null;
  }
  if (!response.ok) {
    const error = (body as { error?: string; detail?: string } | null)?.error ?? `http_${response.status}`;
    throw new ManagerError(error, response.status, (body as { detail?: string } | null)?.detail);
  }
  return body as T;
}

export async function listClients(fetchImpl?: FetchLike): Promise<ManagerClient[]> {
  const body = await managerFetch<{ clients: ManagerClient[] }>("/clients", {}, fetchImpl);
  return body.clients ?? [];
}

export async function getClient(id: string, fetchImpl?: FetchLike): Promise<ManagerClient> {
  return managerFetch<ManagerClient>(`/clients/${encodeURIComponent(id)}`, {}, fetchImpl);
}

export async function createClient(
  input: { server: string; username: string; memory?: string; label?: string },
  fetchImpl?: FetchLike,
): Promise<ManagerClient> {
  return managerFetch<ManagerClient>("/clients", { method: "POST", body: JSON.stringify(input) }, fetchImpl);
}

export async function stopClient(id: string, fetchImpl?: FetchLike): Promise<void> {
  await managerFetch(`/clients/${encodeURIComponent(id)}`, { method: "DELETE" }, fetchImpl);
}
