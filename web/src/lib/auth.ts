import { createHash, createHmac, timingSafeEqual } from "node:crypto";

/**
 * Token gate for every console API.
 *
 * PO 2026-12-11: **ein Agent, eine Session, jeder steuert.** Es gibt keine
 * getrennte Lese-Rolle mehr — wer das Token hat, sieht und steuert dieselbe
 * Session. `AIBRAIN_WEB_VIEW_TOKEN` bleibt aus Kompatibilität gültig (alte
 * Links, Skripte), gewährt aber jetzt ebenfalls volle Steuerung.
 *
 * Production rule (WEB-2 "Token-Pflicht"): the console refuses to serve RCON
 * power to anonymous callers. Without `AIBRAIN_WEB_TOKEN` the API fails closed
 * with 503 instead of silently allowing everyone — an accidentally unset token
 * must never turn the console into an open RCON proxy.
 *
 * WEB-5 AC3/AC6: two tokens, `operator` (AIBRAIN_WEB_TOKEN) and `viewer`
 * (AIBRAIN_WEB_VIEW_TOKEN, optional). A browser exchanges the token once for a
 * signed HttpOnly cookie (`issueSession`), so the code never sits in
 * sessionStorage where injected script could read it. The token header stays
 * supported for scripts and for the public proxy, which injects it server-side.
 *
 * Comparisons are timing-safe (hash both sides, then compare the digests) so a
 * wrong token cannot be guessed byte by byte.
 */

const MAX_FAILURES = 20;
const WINDOW_MS = 60_000;
const failures = new Map<string, { count: number; resetAt: number }>();

export const SESSION_COOKIE = "aibrain_session";
export const SESSION_TTL_SECONDS = 12 * 60 * 60;

export type Role = "viewer" | "operator";
export type Principal = { role: Role; via: "bearer" | "legacy-header" | "cookie" };

export type AuthErrorBody = {
  ok: false;
  error: "web_token_not_configured" | "unauthorized" | "too_many_auth_failures" | "forbidden";
  detail?: string;
};

function digest(value: string): Buffer {
  return createHash("sha256").update(value, "utf8").digest();
}

function clientKey(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for") ?? "";
  const first = forwarded.split(",")[0]?.trim();
  return first || request.headers.get("x-real-ip") || "local";
}

function headerToken(request: Request): { token: string; via: "bearer" | "legacy-header" } | null {
  const header = request.headers.get("x-aibrain-token");
  if (header) return { token: header, via: "legacy-header" };
  const authorization = request.headers.get("authorization") ?? "";
  const match = authorization.match(/^Bearer\s+(.+)$/i);
  if (match) return { token: match[1].trim(), via: "bearer" };
  return null;
}

/** Operator token is mandatory in production; the viewer token is optional. */
export function authConfig(): { configured: boolean; viewerConfigured: boolean } {
  return {
    configured: (process.env.AIBRAIN_WEB_TOKEN ?? "").trim().length > 0,
    viewerConfigured: (process.env.AIBRAIN_WEB_VIEW_TOKEN ?? "").trim().length > 0,
  };
}

/** Maps a plain token to its role, or null. Checks both roles in constant shape. */
export function roleForToken(provided: string): Role | null {
  const given = provided.trim();
  if (!given) return null;
  const operator = (process.env.AIBRAIN_WEB_TOKEN ?? "").trim();
  const viewer = (process.env.AIBRAIN_WEB_VIEW_TOKEN ?? "").trim();
  const candidate = digest(given);
  let role: Role | null = null;
  if (operator && timingSafeEqual(candidate, digest(operator))) role = "operator";
  // Kein Nur-Lese-Zugang mehr: eine Session, alle steuern (PO 11.12.).
  if (viewer && role === null && timingSafeEqual(candidate, digest(viewer))) role = "operator";
  return role;
}

function sessionSecret(): string {
  return (process.env.AIBRAIN_SESSION_SECRET ?? "").trim();
}

function sign(payload: string): string | null {
  const secret = sessionSecret();
  if (!secret) return null;
  return createHmac("sha256", secret).update(payload, "utf8").digest("base64url");
}

/** `v1.<role>.<exp>.<hmac>` — stateless, so a restart keeps people signed in. */
export function issueSession(role: Role, ttlSeconds = SESSION_TTL_SECONDS, now = Date.now()): string | null {
  const exp = Math.floor(now / 1000) + ttlSeconds;
  const payload = `v1.${role}.${exp}`;
  const mac = sign(payload);
  return mac ? `${payload}.${mac}` : null;
}

export function verifySession(value: string, now = Date.now()): Role | null {
  if (!value) return null;
  const parts = value.split(".");
  if (parts.length !== 4 || parts[0] !== "v1") return null;
  const [, roleValue, expValue, mac] = parts;
  if (roleValue !== "operator" && roleValue !== "viewer") return null;
  const exp = Number(expValue);
  if (!Number.isInteger(exp) || exp * 1000 <= now) return null;
  const expected = sign(`v1.${roleValue}.${expValue}`);
  if (!expected) return null;
  const given = Buffer.from(mac, "utf8");
  const want = Buffer.from(expected, "utf8");
  if (given.length !== want.length || !timingSafeEqual(given, want)) return null;
  return roleValue;
}

export function cookieValue(request: Request): string {
  const raw = request.headers.get("cookie") ?? "";
  for (const part of raw.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name === SESSION_COOKIE) return rest.join("=");
  }
  return "";
}

/** Who is calling, if anyone. Header tokens win over the cookie. */
export function principalFrom(request: Request): Principal | null {
  const header = headerToken(request);
  if (header) {
    const role = roleForToken(header.token);
    return role ? { role, via: header.via } : null;
  }
  const role = verifySession(cookieValue(request));
  return role ? { role, via: "cookie" } : null;
}

/**
 * WEB-8: the entry page must be able to ask "who is this?" before anyone signs
 * in. A missing cookie is not an error — it is the normal first visit — so the
 * probe answers honestly instead of painting three 401s into the browser
 * console. Nothing leaks: a session is bound to the browser's sid cookie, so an
 * anonymous caller has no session to see. Every route that can steer the bot
 * keeps failing closed through `authFailure`.
 */
export function identityProbe(request: Request): { signedIn: boolean; role: Role | null; configured: boolean } {
  const principal = principalFrom(request);
  return { signedIn: principal !== null, role: principal?.role ?? null, configured: authConfig().configured };
}

/** `Set-Cookie` for a successful login; TLS requests get `Secure`. */
export function sessionCookie(value: string, request: Request, maxAge = SESSION_TTL_SECONDS): string {
  const forwardedProto = (request.headers.get("x-forwarded-proto") ?? "").split(",")[0]?.trim().toLowerCase();
  const secure = forwardedProto === "https" || new URL(request.url).protocol === "https:";
  return [
    `${SESSION_COOKIE}=${value}`,
    "Path=/",
    "HttpOnly",
    "SameSite=Strict",
    `Max-Age=${maxAge}`,
    ...(secure ? ["Secure"] : []),
  ].join("; ");
}

export function clearedSessionCookie(request: Request): string {
  return sessionCookie("", request, 0);
}

/**
 * Returns a ready-made error response when the request may not proceed,
 * `null` when it is authorized for `role`. Call at the top of every route.
 */
export function authFailure(request: Request, role: Role = "operator"): Response | null {
  if (!authConfig().configured) {
    return Response.json(
      {
        ok: false,
        error: "web_token_not_configured",
        detail: "Server: AIBRAIN_WEB_TOKEN setzen, sonst ist die Konsole gesperrt.",
      } satisfies AuthErrorBody,
      { status: 503, headers: { "cache-control": "no-store" } },
    );
  }

  const key = clientKey(request);
  const now = Date.now();
  const bucket = failures.get(key);
  if (bucket && bucket.resetAt > now && bucket.count >= MAX_FAILURES) {
    return Response.json(
      {
        ok: false,
        error: "too_many_auth_failures",
        detail: "Zu viele Fehlversuche. Eine Minute warten.",
      } satisfies AuthErrorBody,
      {
        status: 429,
        headers: { "cache-control": "no-store", "retry-after": String(Math.ceil((bucket.resetAt - now) / 1000)) },
      },
    );
  }

  const principal = principalFrom(request);
  if (principal) {
    failures.delete(key);
    if (role === "operator" && principal.role !== "operator") {
      return Response.json(
        {
          ok: false,
          error: "forbidden",
          detail: "Nur Betrachter-Zugang: Steuern braucht den Operator-Zugangscode.",
        } satisfies AuthErrorBody,
        { status: 403, headers: { "cache-control": "no-store" } },
      );
    }
    return null;
  }

  if (bucket && bucket.resetAt > now) {
    bucket.count += 1;
  } else {
    failures.set(key, { count: 1, resetAt: now + WINDOW_MS });
  }

  return Response.json(
    { ok: false, error: "unauthorized", detail: "Control-Token fehlt oder ist falsch." } satisfies AuthErrorBody,
    { status: 401, headers: { "cache-control": "no-store" } },
  );
}

/** Operator-only convenience kept for the older tests and simple callers. */
export function requireAuth(request: Request): Response | null {
  return authFailure(request, "operator");
}

/** Test hook: the failure counter is process state. */
export function resetAuthFailures(): void {
  failures.clear();
}
