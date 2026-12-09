import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { getAccount, usageFile } from "../accounts";
import { startTask, completeTask } from "../quota";
import {
  closesTask,
  outcomeOf,
  parseTelemetry,
  peekPending,
  resetPending,
  setPending,
  takePending,
  taskIdFromOutput,
  telemetryDetail,
} from "../ledger";
import type { UsageLine } from "../accounts";

/** Verbatim shape of a real record (testserver-survival, 2026-12-09 01:35). */
const TELEMETRY = JSON.stringify({
  schema: "aibrain.usage/1",
  task_id: "20261209-013543-4d9a",
  task: "pflanze 2 Fichten-Setzlinge auf Gras neben dir",
  source: "command",
  duration_ms: 13159,
  outcome: "OK",
  llm: { calls: 6, usd: 0.002621772 },
});

let dir: string;
const ENV = { ...process.env };

beforeEach(() => {
  dir = mkdtempSync(path.join(tmpdir(), "aibrain-ledger-"));
  process.env.AIBRAIN_DATA_DIR = path.join(dir, "data");
  process.env.AIBRAIN_USAGE_FILE = path.join(dir, "state", "usage.jsonl");
  resetPending();
});

afterEach(() => {
  resetPending();
  process.env = { ...ENV };
  rmSync(dir, { recursive: true, force: true });
});

function start(): UsageLine {
  const started = startTask("local", { source: "task", task: "pflanze 2 Setzlinge" });
  if (!started.ok) throw new Error("quota");
  return started.usage;
}

describe("BIZ-1 AC5 ledger join", () => {
  it("reads the task id the mod prints with the start confirmation", () => {
    const output = "AIBrain-Agent gestartet: pflanze 2 Setzlinge || id 20261209-013543-4d9a";
    expect(taskIdFromOutput(output)).toBe("20261209-013543-4d9a");
  });

  it("does not mistake the agent status line for a task id", () => {
    expect(taskIdFromOutput("AGENT busy || task idle || thinking (step 3/18)")).toBeNull();
  });

  it("parses the telemetry line even when RCON decorates it", () => {
    const telemetry = parseTelemetry(`§7${TELEMETRY}§r`);
    expect(telemetry?.taskId).toBe("20261209-013543-4d9a");
    expect(telemetry?.durationMs).toBe(13159);
    expect(telemetry?.calls).toBe(6);
    expect(telemetry?.usd).toBeCloseTo(0.002621772, 9);
    expect(outcomeOf(telemetry!)).toBe("ok");
  });

  it("covers a failed run without turning it into a success", () => {
    const telemetry = parseTelemetry(TELEMETRY.replace('"outcome":"OK"', '"outcome":"FAIL guard: panic"'));
    expect(outcomeOf(telemetry!)).toBe("failed");
  });

  it("only closes the line whose task id matches", () => {
    const entry = { usage: start(), startedAt: Date.now(), taskId: "20261209-013543-4d9a" };
    setPending("sid-a", entry);
    const other = parseTelemetry(TELEMETRY.replace("4d9a", "aaaa"));
    setPending("sid-a", entry);
    expect(closesTask(entry, other)).toBe(false);
    expect(peekPending("sid-a")).not.toBeNull();
    const own = parseTelemetry(TELEMETRY);
    expect(closesTask(entry, own)).toBe(true);
    expect(telemetryDetail(own!)).toContain("6 LLM-Aufrufe");
  });

  it("writes task id, real duration and LLM cost into the finish line", () => {
    const usage = start();
    setPending("sid-a", { usage, startedAt: Date.now(), taskId: "20261209-013543-4d9a" });
    const entry = takePending("sid-a");
    expect(peekPending("sid-a")).toBeNull();
    const telemetry = parseTelemetry(TELEMETRY)!;
    completeTask(entry!.usage, outcomeOf(telemetry), telemetry.durationMs, telemetryDetail(telemetry), {
      taskId: telemetry.taskId,
      llmUsd: telemetry.usd,
      llmCalls: telemetry.calls,
    });
    const lines = readFileSync(usageFile(), "utf8")
      .trim()
      .split("\n")
      .map((line) => JSON.parse(line) as Record<string, unknown>);
    const finish = lines.find((line) => line.phase === "finish")!;
    expect(finish.outcome).toBe("ok");
    expect(finish.taskId).toBe("20261209-013543-4d9a");
    expect(finish.durationMs).toBe(13159);
    expect(finish.llmUsd).toBeCloseTo(0.002621772, 9);
    expect(finish.llmCalls).toBe(6);
    // quota.used is the number of starts, untouched by the finish line
    expect(getAccount().used).toBe(1);
  });

  it("rejects a telemetry line that is not ours (wrong schema, truncated JSON)", () => {
    expect(parseTelemetry('{"schema":"other"}')).toBeNull();
    expect(parseTelemetry('{"schema":"aibrain.usage/1","task_id":"2026')).toBeNull();
    expect(parseTelemetry("no json here")).toBeNull();
  });
});
