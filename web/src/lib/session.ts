import { randomUUID } from "node:crypto";

import type { RconTarget } from "./rcon";

/**
 * The session form connects the console to the player's own server. The
 * password is kept in process memory only (never on disk, never in a response)
 * and a session expires automatically.
 *
 * WEB-5: one session per browser, not one per process. The console is meant to
 * be reachable by more than one person (LAN demo, later public), so the RCON
 * target lives in a map keyed by a random id that the browser carries in an
 * httpOnly cookie. Without the cookie nobody can reach a session that belongs
 * to another browser — and a poll from one tab can never close another user's
 * ledger line.
 */
export type Session = RconTarget & {
  bot: string;
  /** BIZ-2: active specialist role, null = all-rounder. */
  role: string | null;
  createdAt: number;
  lastSeen: number;
};

const TTL_MS = 2 * 60 * 60 * 1000;
/** Hard cap: each session holds a password in RAM and can spawn a bot. */
export const MAX_SESSIONS = 32;

const sessions = new Map<string, Session>();

export function newSessionId(): string {
  return randomUUID();
}

/** Drop expired sessions; called on every lookup so RAM does not grow. */
export function pruneSessions(now = Date.now()): void {
  for (const [id, session] of sessions) {
    if (now - session.lastSeen > TTL_MS) sessions.delete(id);
  }
}

export function sessionCount(): number {
  pruneSessions();
  return sessions.size;
}

export function putSession(
  id: string,
  input: RconTarget & { bot: string; role?: string | null },
): Session | null {
  pruneSessions();
  const existing = sessions.get(id);
  if (!existing && sessions.size >= MAX_SESSIONS) return null;
  const session = { ...input, role: input.role ?? null, createdAt: Date.now(), lastSeen: Date.now() };
  sessions.set(id, session);
  return session;
}

export function setSessionRole(id: string, role: string | null): Session | null {
  const session = sessions.get(id);
  if (session) session.role = role;
  return session ?? null;
}

export function getSession(id: string | null | undefined): Session | null {
  if (!id) return null;
  pruneSessions();
  const session = sessions.get(id);
  if (!session) return null;
  if (Date.now() - session.lastSeen > TTL_MS) {
    sessions.delete(id);
    return null;
  }
  session.lastSeen = Date.now();
  return session;
}

/** Without an id the whole store is cleared (test hook and shutdown). */
export function clearSession(id?: string): void {
  if (id) sessions.delete(id);
  else sessions.clear();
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
