/**
 * WEB-5: per-IP rate limits, one bucket per endpoint class.
 *
 * WHY: the token gate alone does not stop a caller who already has a token (or
 * is guessing one) from spawning sessions, flooding RCON or burning LLM budget.
 * Limits are cheap, in-process and per class, so a slow status poll never eats
 * the budget of a task start.
 *
 * State is process memory: one console container, one budget. With several
 * instances the effective limit multiplies — acceptable today, see WEB-5
 * "Was wäre, wenn …".
 *
 * Sliding window of timestamps per key instead of a counter: a fixed window
 * lets a caller send 2× the limit around the boundary.
 */

export type LimitClass = "auth" | "command" | "task" | "sessions-create" | "ping" | "read";

export const LIMITS: Record<LimitClass, { max: number; windowMs: number }> = {
  // login/connect attempts. 10/min costs a brute force ~200 years for a
  // 32-byte token, yet leaves room for a user who mistypes several times;
  // auth.ts adds the harder lock after repeated wrong tokens.
  auth: { max: 10, windowMs: 60_000 },
  // RCON commands from the drawer
  command: { max: 30, windowMs: 60_000 },
  // agent tasks: every start costs an LLM run and a slot in the ledger
  task: { max: 6, windowMs: 60_000 },
  // a session holds RCON credentials in memory (max 32) and can touch a
  // foreign server — keep creation rare
  "sessions-create": { max: 3, windowMs: 3_600_000 },
  // the entry page pings while the user types (700 ms debounce)
  ping: { max: 60, windowMs: 60_000 },
  // status polling (every 2 s in an open console) and read-only views
  read: { max: 120, windowMs: 60_000 },
};

export type LimitResult = { ok: true; remaining: number } | { ok: false; retryAfter: number; rejected: number };

const hits = new Map<string, number[]>();
const rejected = new Map<string, number>();
let lastSweep = 0;

/** Same derivation as auth.ts: first X-Forwarded-For entry only behind a proxy. */
export function clientIp(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for") ?? "";
  const first = forwarded.split(",")[0]?.trim();
  return first || request.headers.get("x-real-ip") || "local";
}

/**
 * Count one request in `<key>|<class>`. `now` is injectable so tests do not
 * sleep. `rejected` counts blocked attempts inside the current window: the
 * caller audits only the first one, otherwise a flood would write the audit
 * log full in seconds.
 */
export function checkLimit(cls: LimitClass, key: string, now = Date.now()): LimitResult {
  const { max, windowMs } = LIMITS[cls];
  sweep(now);
  const storeKey = `${key}|${cls}`;
  const seen = (hits.get(storeKey) ?? []).filter((at) => now - at < windowMs);
  if (seen.length >= max) {
    const blocked = (rejected.get(storeKey) ?? 0) + 1;
    rejected.set(storeKey, blocked);
    hits.set(storeKey, seen);
    const retryAfter = Math.max(1, Math.ceil((seen[0] + windowMs - now) / 1000));
    return { ok: false, retryAfter, rejected: blocked };
  }
  seen.push(now);
  hits.set(storeKey, seen);
  return { ok: true, remaining: max - seen.length };
}

/** Drop stale keys so a long-running process does not grow without bound. */
function sweep(now: number): void {
  if (now - lastSweep < 5 * 60_000) return;
  lastSweep = now;
  const longest = Math.max(...Object.values(LIMITS).map((limit) => limit.windowMs));
  for (const [key, times] of hits) {
    if (times.length === 0 || now - times[times.length - 1] >= longest) {
      hits.delete(key);
      rejected.delete(key);
    }
  }
}

export function resetLimits(): void {
  hits.clear();
  rejected.clear();
  lastSweep = 0;
}
