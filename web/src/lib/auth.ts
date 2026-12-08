import { createHash, timingSafeEqual } from "node:crypto";

/**
 * Token gate for every console API.
 *
 * Production rule (WEB-2 "Token-Pflicht"): the console refuses to serve RCON
 * power to anonymous callers. Without `AIBRAIN_WEB_TOKEN` the API fails closed
 * with 503 instead of silently allowing everyone — an accidentally unset token
 * must never turn the console into an open RCON proxy.
 *
 * The comparison is timing-safe (hash both sides, then compare the digests) so
 * a wrong token cannot be guessed byte by byte.
 */

const MAX_FAILURES = 20;
const WINDOW_MS = 60_000;
const failures = new Map<string, { count: number; resetAt: number }>();

export type AuthErrorBody = {
  ok: false;
  error: "web_token_not_configured" | "unauthorized" | "too_many_auth_failures";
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

function providedToken(request: Request): string {
  const header = request.headers.get("x-aibrain-token");
  if (header) return header;
  const authorization = request.headers.get("authorization") ?? "";
  const match = authorization.match(/^Bearer\s+(.+)$/i);
  return match ? match[1].trim() : "";
}

/**
 * Returns a ready-made error response when the request may not proceed,
 * `null` when it is authorized. Call at the top of every route handler.
 */
export function requireAuth(request: Request): Response | null {
  const expected = (process.env.AIBRAIN_WEB_TOKEN ?? "").trim();
  if (!expected) {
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

  if (timingSafeEqual(digest(providedToken(request)), digest(expected))) {
    failures.delete(key);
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

/** Test hook: the failure counter is process state. */
export function resetAuthFailures(): void {
  failures.clear();
}
