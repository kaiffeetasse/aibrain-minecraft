import type { UsageLine } from "./accounts";

/**
 * BIZ-1 AC5: the account ledger must point at the real agent run it paid for.
 *
 * `aibrain task` only *dispatches* the task over RCON (the LLM loop runs
 * afterwards), so writing the finish line right after the dispatch claimed a
 * success and a 74 ms duration for a run that had not started yet. Instead the
 * web stores the mod's task id (`AgentController.lastTaskId`) and closes the
 * ledger line on the next status poll, once `aibrain usage last` shows the
 * telemetry record with that id. Then every `finish` line carries task id,
 * real duration and real LLM cost, and `scripts/usage_reconcile.py` can join
 * the two files exactly instead of guessing by timestamp.
 */
export type TaskPending = {
  usage: UsageLine;
  startedAt: number;
  taskId: string;
};

export type Telemetry = {
  taskId: string;
  durationMs: number;
  outcome: string;
  usd: number;
  calls: number;
};

/**
 * WEB-5: the open ledger line belongs to the browser that started the task.
 * A status poll from a second tab or a second user must not close it, so the
 * map is keyed by the session id (the same id the session store uses).
 */
const pending = new Map<string, TaskPending>();

export function setPending(sid: string, entry: TaskPending): void {
  pending.set(sid, entry);
}

export function peekPending(sid: string | null | undefined): TaskPending | null {
  if (!sid) return null;
  return pending.get(sid) ?? null;
}

export function takePending(sid: string | null | undefined): TaskPending | null {
  if (!sid) return null;
  const current = pending.get(sid) ?? null;
  pending.delete(sid);
  return current;
}

/** Test hook: forget every pending entry. */
export function resetPending(sid?: string): void {
  if (sid) pending.delete(sid);
  else pending.clear();
}

/**
 * The mod answers `AIBrain-Agent gestartet: <task> || id 20261209-013543-4d9a`.
 * Task text is validated to be single-line and quote-free at the API border,
 * so the id is the last token.
 */
export function taskIdFromOutput(output: string): string | null {
  const match = / \|\| id ([0-9a-z-]{8,32})\s*$/i.exec(output.trim());
  return match ? match[1] : null;
}

/**
 * `aibrain usage last` prints one `aibrain.usage/1` line. RCON may decorate the
 * answer, so the JSON object is cut out instead of parsed as a whole.
 */
export function parseTelemetry(raw: string): Telemetry | null {
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start === -1 || end <= start) return null;
  let json: Record<string, unknown>;
  try {
    json = JSON.parse(raw.slice(start, end + 1)) as Record<string, unknown>;
  } catch {
    return null;
  }
  if (json.schema !== "aibrain.usage/1") return null;
  const taskId = typeof json.task_id === "string" ? json.task_id : "";
  const durationMs = typeof json.duration_ms === "number" ? json.duration_ms : -1;
  const outcome = typeof json.outcome === "string" ? json.outcome : "";
  if (!taskId || durationMs < 0 || !outcome) return null;
  const llm = (json.llm ?? {}) as Record<string, unknown>;
  const usd = typeof llm.usd === "number" ? llm.usd : 0;
  const calls = typeof llm.calls === "number" ? llm.calls : 0;
  return { taskId, durationMs, outcome, usd, calls };
}

/** Only a telemetry record with the same task id closes this ledger line. */
export function closesTask(entry: TaskPending, telemetry: Telemetry | null): telemetry is Telemetry {
  return Boolean(telemetry && telemetry.taskId === entry.taskId);
}

export function outcomeOf(telemetry: Telemetry): "ok" | "failed" {
  return telemetry.outcome.trim().toUpperCase().startsWith("OK") ? "ok" : "failed";
}

/** Human line for the ledger's `detail`, so a bill can be explained. */
export function telemetryDetail(telemetry: Telemetry): string {
  return `task_id ${telemetry.taskId}; ${telemetry.calls} LLM-Aufrufe; $${telemetry.usd.toFixed(4)}; ${telemetry.outcome}`;
}
