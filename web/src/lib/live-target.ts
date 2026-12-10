import { envTarget, type RconTarget } from "./rcon";
import { getSession } from "./session";
import { sessionIdFrom } from "./session-id";

/**
 * Which server does a read route talk to (WEB-3 3c)?
 *
 * The chat (WEB-8) knows its server from the session cookie; the classic
 * console (`/connect`, `/dashboard`) uses the env-configured server and a
 * token. Both paths end in the same RCON call, so the live stream, the history
 * and the queue resolve their target here instead of duplicating the rule.
 */
export function targetFor(request: Request): { target: RconTarget; source: "session" | "env" } | null {
  const session = getSession(sessionIdFrom(request));
  if (session) {
    return { target: { host: session.host, port: session.port, password: session.password }, source: "session" };
  }
  const env = envTarget();
  return env ? { target: env, source: "env" } : null;
}
