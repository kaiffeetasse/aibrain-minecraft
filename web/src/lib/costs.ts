/**
 * WEB-6 (part 6b): what a task really costs.
 *
 * The mod writes one `aibrain.usage/1` line per finished task into
 * `<server>/config/aibrain/telemetry/usage.jsonl` (TOK-1). That file is the
 * only source that carries both token counts and USD, so the console reads it
 * instead of re-deriving prices from the web ledger (`state/usage.jsonl`) —
 * the ledger knows when a task was booked, not what the model charged.
 *
 * Honesty rules that the story asks for and this module enforces:
 *  - a task without a price contributes nothing and is counted separately
 *    (`unpriced`), so a missing `llm.price` never turns into a silent `0`;
 *  - `estimated` USD is flagged and shown with "≈";
 *  - timestamps in the telemetry are written without a zone; ECMAScript parses
 *    those as local time, and the day windows are local calendar days.
 */

export type UsageLlm = {
  calls?: number;
  prompt?: number;
  completion?: number;
  cacheHit?: number;
  cacheMiss?: number;
  reasoning?: number;
  usd?: number | null;
  latencyMs?: number;
  estimated?: boolean;
};

export type UsageLine = {
  schema?: string;
  task_id?: string;
  task?: string;
  source?: string;
  variant?: string;
  started?: string;
  ended?: string;
  duration_ms?: number;
  outcome?: string;
  model?: string;
  role?: string;
  price?: { currency?: string };
  priced?: boolean;
  llm?: UsageLlm | null;
};

export type TaskCost = {
  taskId: string;
  task: string;
  started: string;
  startedAt: number | null;
  outcome: string;
  source: string;
  role: string | null;
  model: string | null;
  calls: number;
  prompt: number;
  cacheHit: number;
  completion: number;
  usd: number | null;
  estimated: boolean;
  durationMs: number;
};

export type CostBucket = {
  tasks: number;
  ok: number;
  calls: number;
  prompt: number;
  cacheHit: number;
  completion: number;
  usd: number;
  unpriced: number;
  estimated: number;
  playSeconds: number;
  usdPerPlayHour: number | null;
};

export type CostReport = {
  days: number;
  now: string;
  today: CostBucket;
  window: CostBucket;
  byModel: Record<string, { tasks: number; usd: number; unpriced: number }>;
  byRole: Record<string, { tasks: number; usd: number }>;
  bySource: Record<string, { tasks: number; usd: number }>;
  tasks: TaskCost[];
  price: { configured: boolean; currency: string; unpriced: number };
};

export const USAGE_SCHEMA = "aibrain.usage/1";

function num(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

/** Telemetry task names are JSON-escaped strings with quotes; trim them for display. */
export function cleanTask(name: unknown, fallback = "Aufgabe"): string {
  if (typeof name !== "string") return fallback;
  const trimmed = name.trim().replace(/^"|"$/g, "");
  return trimmed.length ? trimmed : fallback;
}

export function parseUsage(text: string): UsageLine[] {
  const lines: UsageLine[] = [];
  for (const raw of text.split("\n")) {
    const trimmed = raw.trim();
    if (!trimmed) continue;
    try {
      const parsed = JSON.parse(trimmed) as UsageLine;
      if (parsed && typeof parsed === "object" && parsed.schema === USAGE_SCHEMA) lines.push(parsed);
    } catch {
      // A half-written last line must not blank the whole cost view.
    }
  }
  return lines;
}

/** Local time for zone-less ISO strings, which is what ECMAScript specifies. */
export function parseStarted(value: unknown): number | null {
  if (typeof value !== "string" || !value) return null;
  const at = new Date(value).getTime();
  return Number.isFinite(at) ? at : null;
}

export function toTaskCost(line: UsageLine): TaskCost {
  const usd = line.llm?.usd;
  const priced = line.priced === false || typeof usd !== "number" || !Number.isFinite(usd) ? null : usd;
  return {
    taskId: typeof line.task_id === "string" && line.task_id ? line.task_id : "—",
    task: cleanTask(line.task),
    started: typeof line.started === "string" ? line.started : "",
    startedAt: parseStarted(line.started),
    outcome: typeof line.outcome === "string" ? line.outcome : "—",
    source: typeof line.source === "string" ? line.source : "task",
    role: typeof line.role === "string" ? line.role : null,
    model: typeof line.model === "string" ? line.model : null,
    calls: num(line.llm?.calls),
    prompt: num(line.llm?.prompt),
    cacheHit: num(line.llm?.cacheHit),
    completion: num(line.llm?.completion),
    usd: priced,
    estimated: line.llm?.estimated === true,
    durationMs: num(line.duration_ms),
  };
}

/**
 * One line per task. A task that appears in two server directories (copied
 * config) or twice in one file must be counted once — keyed by task_id, with
 * the richest line winning.
 */
export function taskCosts(lines: UsageLine[]): TaskCost[] {
  const byId = new Map<string, TaskCost>();
  for (const line of lines) {
    const cost = toTaskCost(line);
    const key = cost.taskId !== "—" ? cost.taskId : `${cost.task}:${cost.started}`;
    const previous = byId.get(key);
    if (!previous || richer(cost, previous)) byId.set(key, cost);
  }
  return [...byId.values()].sort((a, b) => (b.startedAt ?? 0) - (a.startedAt ?? 0));
}

function richer(next: TaskCost, previous: TaskCost): boolean {
  if (previous.usd === null && next.usd !== null) return true;
  if (previous.usd !== null && next.usd === null) return false;
  return next.calls > previous.calls;
}

export function emptyBucket(): CostBucket {
  return {
    tasks: 0,
    ok: 0,
    calls: 0,
    prompt: 0,
    cacheHit: 0,
    completion: 0,
    usd: 0,
    unpriced: 0,
    estimated: 0,
    playSeconds: 0,
    usdPerPlayHour: null,
  };
}

export function bucket(costs: TaskCost[]): CostBucket {
  const result = emptyBucket();
  for (const cost of costs) {
    result.tasks += 1;
    if (/^ok/i.test(cost.outcome)) result.ok += 1;
    result.calls += cost.calls;
    result.prompt += cost.prompt;
    result.cacheHit += cost.cacheHit;
    result.completion += cost.completion;
    result.playSeconds += cost.durationMs / 1000;
    if (cost.estimated) result.estimated += 1;
    if (cost.usd === null) result.unpriced += 1;
    else result.usd += cost.usd;
  }
  result.usdPerPlayHour = result.playSeconds > 0 ? (result.usd / result.playSeconds) * 3600 : null;
  return result;
}

/** Start of the local calendar day that contains `at`. */
export function startOfDay(at: number): number {
  const date = new Date(at);
  date.setHours(0, 0, 0, 0);
  return date.getTime();
}

export function report(lines: UsageLine[], now: number, days = 7): CostReport {
  const span = Math.min(30, Math.max(1, Math.round(days)));
  const costs = taskCosts(lines);
  const from = startOfDay(now) - (span - 1) * 24 * 3600_000;
  const dayStart = startOfDay(now);
  const inWindow = costs.filter((cost) => cost.startedAt !== null && cost.startedAt >= from && cost.startedAt <= now);
  const today = inWindow.filter((cost) => (cost.startedAt ?? 0) >= dayStart);

  const byModel: CostReport["byModel"] = {};
  const byRole: CostReport["byRole"] = {};
  const bySource: CostReport["bySource"] = {};
  for (const cost of inWindow) {
    const model = cost.model ?? "unbekannt";
    const modelEntry = byModel[model] ?? { tasks: 0, usd: 0, unpriced: 0 };
    modelEntry.tasks += 1;
    if (cost.usd === null) modelEntry.unpriced += 1;
    else modelEntry.usd += cost.usd;
    byModel[model] = modelEntry;

    const role = cost.role ?? "allrounder";
    const roleEntry = byRole[role] ?? { tasks: 0, usd: 0 };
    roleEntry.tasks += 1;
    if (cost.usd !== null) roleEntry.usd += cost.usd;
    byRole[role] = roleEntry;

    const sourceEntry = bySource[cost.source] ?? { tasks: 0, usd: 0 };
    sourceEntry.tasks += 1;
    if (cost.usd !== null) sourceEntry.usd += cost.usd;
    bySource[cost.source] = sourceEntry;
  }

  const window = bucket(inWindow);
  return {
    days: span,
    now: new Date(now).toISOString(),
    today: bucket(today),
    window,
    byModel,
    byRole,
    bySource,
    tasks: inWindow,
    price: {
      configured: inWindow.some((cost) => cost.usd !== null),
      currency: lines.find((line) => line.price?.currency)?.price?.currency ?? "USD",
      unpriced: window.unpriced,
    },
  };
}

/** "$0.0022", "≈$0.0018" for estimated, "Preis fehlt" instead of a fake zero. */
export function fmtCost(usd: number | null, estimated = false): string {
  if (usd === null) return "Preis fehlt";
  const value = usd >= 0.01 ? usd.toFixed(2) : usd.toFixed(4);
  return `${estimated ? "≈" : ""}$${value}`;
}

export function fmtTokens(value: number): string {
  return value.toLocaleString("de-DE");
}
