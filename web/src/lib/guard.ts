/**
 * WEB-5: one entry check for every API route — rate limit, then token, and an
 * audit line for refusals on routes that steer the bot.
 *
 * Why a wrapper instead of middleware: route handlers know their class and
 * whether the action is worth an audit line; a global middleware would have to
 * map paths to classes twice and still not know the principal.
 *
 * Order is deliberate: 429 before 401, so a caller who is guessing tokens is
 * slowed down even before the timing-safe comparison runs.
 */

import { appendAudit, shortIp } from "./audit";
import { requireAuth } from "./auth";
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

function noStore(body: unknown, status: number, extra: Record<string, string> = {}) {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...extra } });
}

function deny(request: Request, meta: GuardMeta, error: string, outcome: string, status: number) {
  if (meta.audit) {
    appendAudit({
      actor: "unauthenticated",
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
 * `cls` is the endpoint class from ratelimit.ts.
 */
export function guard(request: Request, cls: LimitClass, meta: GuardMeta): Response | null {
  const limited = throttle(request, cls, meta);
  if (limited) return limited;

  const denied = requireAuth(request);
  if (denied) {
    deny(request, meta, denied.status === 503 ? "auth_not_configured" : "unauthorized", denied.status === 503 ? "error" : "denied", denied.status);
    return denied;
  }
  return null;
}

/** Read-only convenience for the many GET handlers: guard + no audit on refusal. */
export function guardRead(request: Request, route: string, action = "read"): Response | null {
  return guard(request, "read", { route, action });
}
