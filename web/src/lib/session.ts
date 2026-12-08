import type { RconTarget } from "./rcon";

/**
 * The session form connects the console to the player's own server. The
 * password is kept in process memory only (never on disk, never in a response)
 * and a session expires automatically.
 */
export type Session = RconTarget & {
  bot: string;
  /** BIZ-2: active specialist role, null = all-rounder. */
  role: string | null;
  createdAt: number;
  lastSeen: number;
};

const TTL_MS = 2 * 60 * 60 * 1000;
let active: Session | null = null;

export function putSession(input: RconTarget & { bot: string; role?: string | null }): Session {
  active = { ...input, role: input.role ?? null, createdAt: Date.now(), lastSeen: Date.now() };
  return active;
}

export function setSessionRole(role: string | null): Session | null {
  if (active) active.role = role;
  return active;
}

export function getSession(): Session | null {
  if (!active) return null;
  if (Date.now() - active.lastSeen > TTL_MS) {
    active = null;
    return null;
  }
  active.lastSeen = Date.now();
  return active;
}

export function clearSession(): void {
  active = null;
}

/** Never leak the password to the browser. */
export function publicSession(session: Session | null) {
  if (!session) return null;
  return {
    host: session.host,
    port: session.port,
    bot: session.bot,
    role: session.role,
    connectedForSeconds: Math.round((Date.now() - session.createdAt) / 1000),
  };
}
