/**
 * Rate-Limit fuer API-Routen. Frueher steckte hier zusaetzlich die
 * Zugangscode-Pruefung (WEB-5); die Mechanik ist entfernt, Konten/Login kommen
 * spaeter wieder. `guard`/`guardRead` bleiben als stabile Aufrufstellen.
 */

import { appendAudit, shortIp } from "./audit";
import { LIMITS, checkLimit, clientIp, type LimitClass } from "./ratelimit";

export type GuardMeta = {
  route: string;
  /** Audit action name, e.g. `command` or `session.create`. */
  action: string;
  /** Write an audit line when the request is refused (mutating routes only). */
  audit?: boolean;
  /** Short, redacted description of what the caller tried (<= 200 chars). */
  target?: string;
};

function noStore(body: unknown, status: number, extra: Record<string, string> = {}) {
  return Response.json(body, { status, headers: { "cache-control": "no-store", ...extra } });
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

/** Rate limit wrapper; frueher inkl. Token-Pruefung, jetzt nur noch das Limit. */
export function guard(request: Request, cls: LimitClass, meta: GuardMeta, _role?: string): Response | null {
  return throttle(request, cls, meta);
}

/** Read-only convenience for the many GET handlers. */
export function guardRead(request: Request, route: string, action = "read"): Response | null {
  return guard(request, "read", { route, action });
}
