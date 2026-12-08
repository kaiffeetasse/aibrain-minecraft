import { validateTarget } from "./targets";
import type { ManagerClient } from "./manager";

/** Browser-side session form (WEB-2): validation and a safe view of a client. */

const SERVER_RE = /^[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?$/;
const USERNAME_RE = /^[A-Za-z0-9_]{3,16}$/;

export type CreateSession = { server: string; username: string; consent: true; memory?: string; label?: string };

export type CreateResult = { ok: true; value: CreateSession } | { ok: false; error: string };

export function parseCreateSession(body: unknown): CreateResult {
  if (!body || typeof body !== "object") return { ok: false, error: "invalid_body" };
  const input = body as Record<string, unknown>;
  const server = typeof input.server === "string" ? input.server.trim() : "";
  const username = typeof input.username === "string" ? input.username.trim() : "";
  if (!SERVER_RE.test(server)) return { ok: false, error: "invalid_server" };
  const port = server.includes(":") ? Number(server.split(":").at(-1)) : null;
  if (port !== null && (port < 1 || port > 65535)) return { ok: false, error: "invalid_server" };
  if (!USERNAME_RE.test(username)) return { ok: false, error: "invalid_username" };
  if (input.consent !== true) return { ok: false, error: "consent_required" };
  const memory = input.memory === undefined ? undefined : String(input.memory);
  if (memory !== undefined && !/^[1-4]G$/.test(memory)) return { ok: false, error: "invalid_memory" };
  const label = input.label === undefined ? undefined : String(input.label);
  if (label !== undefined && label.length > 80) return { ok: false, error: "invalid_label" };
  return { ok: true, value: { server, username, consent: true, memory, label } };
}

export function hostOf(server: string): string {
  return server.includes(":") ? server.slice(0, server.lastIndexOf(":")) : server;
}

export type SessionView = {
  id: string;
  server: string;
  username: string;
  port: number;
  status: ManagerClient["status"];
  errorCode: string | null;
  error: string | null;
  onlineAt: string | null;
  createdAt: string;
  state: { online: boolean; pos: [number, number, number] | null; health: number | null; food: number | null; detail: string | null };
};

/** Manager payload -> what the page may see (no pid, no internal paths). */
export function sessionView(client: ManagerClient): SessionView {
  const state = client.lastState ?? {};
  return {
    id: client.id,
    server: client.server,
    username: client.username,
    port: client.port,
    status: client.status,
    errorCode: client.errorCode,
    error: client.error,
    onlineAt: client.onlineAt,
    createdAt: client.createdAt,
    state: {
      // status wins: a stopped client keeps its last state for the history,
      // but it is not online any more.
      online: client.status === "online" && Boolean(state.inGame),
      pos: Array.isArray(state.pos) && state.pos.length === 3 ? state.pos : null,
      health: typeof state.health === "number" ? state.health : null,
      food: typeof state.food === "number" ? state.food : null,
      detail: typeof state.detail === "string" ? state.detail : null,
    },
  };
}

/** SSRF gate; `validateTarget` already allows private hosts only in dev mode. */
export async function assertAllowedTarget(server: string): Promise<void> {
  await validateTarget(hostOf(server));
}
