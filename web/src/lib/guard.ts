/**
 * WEB-5: one entry check for every API route — rate limit, then token, then
 * (cookie logins only) an Origin check, and an audit line for refusals on
 * routes that steer the bot.
 *
 * Why a wrapper instead of middleware: route handlers know their class and
 * whether the action is worth an audit line; a global middleware would have to
 * map paths to classes twice and still not know the principal.
 *
 * Order is deliberate: 429 before 401, so a caller who is guessing tokens is
 * slowed down even before the timing-safe comparison runs.
 */

import { appendAudit, shortIp } from "./audit";
import { authFailure, principalFrom, type Role } from "./auth";
import { LIMITS, checkLimit, clientIp, type LimitClass } from "./ratelimit";

export type GuardMeta = {
  route: string;
  /** Audit action name, e.g. `command` or `session.create`. */
  action: string;
  /** Write an audit line when the request is refused (mutating routes only). */
  audit?: boolean;
  /** Short, redacted description of what the caller tried (≤ 200 chars). */
  target?: string;
};

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

function noStore(body: unknown, status: number, extra: Record<string, string> = {}) {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...extra } });
}

function deny(request: Request, meta: GuardMeta, error: string, outcome: string, status: number, actor = "unauthenticated") {
  if (meta.audit) {
    appendAudit({
      actor,
      action: meta.action,
      route: meta.route,
      outcome,
      status,
      error,
      ip: shortIp(clientIp(request)),
      ...(meta.target ? { target: meta.target } : {}),
    });
  }
}

/**
 * AC4: a cookie is attached by the browser automatically, so a foreign page
 * could steer the bot with the user's session. Token headers cannot be forged
 * cross-site, so the check only applies to cookie-authenticated writes.
 * `AIBRAIN_WEB_ORIGIN` may list several origins (public domain, play alias);
 * without it, the request host is the baseline.
 */
export function originAllowed(request: Request): boolean {
  const origin = request.headers.get("origin");
  if (!origin) return true;
  let originHost: string;
  try {
    originHost = new URL(origin).host;
  } catch {
    return false;
  }
  const configured = (process.env.AIBRAIN_WEB_ORIGIN ?? "")
    .split(",")
    .map((entry) => entry.trim())
    .filter(Boolean);
  for (const entry of configured) {
    try {
      if (new URL(entry).host === originHost) return true;
    } catch {
      if (entry === originHost) return true;
    }
  }
  const host = request.headers.get("host") ?? new URL(request.url).host;
  return originHost === host;
}

/**
 * Rate limit only — for the few public routes (health, defaults, login page)
 * that must answer without a token but still deserve a budget.
 */
export function throttle(request: Request, cls: LimitClass, meta: GuardMeta): Response | null {
  const ip = clientIp(request);
  const limit = checkLimit(cls, ip);
  if (!limit.ok) {
    // only the first blocked attempt per window lands in the log
    if (limit.rejected === 1) {
      appendAudit({
        actor: "unauthenticated",
        action: meta.action,
        route: meta.route,
        outcome: "rate_limited",
        status: 429,
        error: "rate_limited",
        limit: cls,
        ip: shortIp(ip),
      });
    }
    return noStore(
      {
        ok: false,
        error: "rate_limited",
        detail: `Zu viele Anfragen (${cls}: ${LIMITS[cls].max} pro ${Math.round(LIMITS[cls].windowMs / 1000)} s). In ${limit.retryAfter} s erneut versuchen.`,
        retryAfter: limit.retryAfter,
      },
      429,
      { "retry-after": String(limit.retryAfter) },
    );
  }

  return null;
}

/**
 * Returns `null` when the request may proceed, otherwise the error response.
 * `role` defaults to operator: every mutating route stays operator-only unless
 * it explicitly asks for `viewer`.
 */
export function guard(request: Request, cls: LimitClass, meta: GuardMeta, role: Role = "operator"): Response | null {
  const limited = throttle(request, cls, meta);
  if (limited) return limited;

  const principal = principalFrom(request);
  if (principal?.via === "cookie" && !SAFE_METHODS.has(request.method) && !originAllowed(request)) {
    deny(request, meta, "bad_origin", "denied", 403, principal.role);
    return noStore(
      {
        ok: false,
        error: "bad_origin",
        detail: "Diese Seite darf die Konsole nicht steuern (fremder Origin).",
      },
      403,
    );
  }

  const denied = authFailure(request, role);
  if (denied) {
    deny(
      request,
      meta,
      denied.status === 503 ? "auth_not_configured" : denied.status === 403 ? "forbidden" : "unauthorized",
      denied.status === 503 ? "error" : "denied",
      denied.status,
      principal?.role ?? "unauthenticated",
    );
    return denied;
  }
  return null;
}

/** Read-only convenience for the many GET handlers: guard + no audit on refusal. */
export function guardRead(request: Request, route: string, action = "read"): Response | null {
  return guard(request, "read", { route, action }, "viewer");
}
