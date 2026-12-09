import { describe, expect, it } from "vitest";

import {
  bucket,
  cleanTask,
  fmtCost,
  parseUsage,
  report,
  startOfDay,
  taskCosts,
  toTaskCost,
} from "../costs";

function line(overrides: Record<string, unknown> = {}) {
  return JSON.stringify({
    schema: "aibrain.usage/1",
    task_id: "20261209-100000-aaaa",
    task: '"Geh 2 Blöcke nach vorne"',
    source: "command",
    started: "2026-12-09T10:00:00",
    ended: "2026-12-09T10:00:10",
    duration_ms: 10_000,
    outcome: "OK",
    role: "lumberjack",
    model: "deepseek-flash",
    llm: {
      calls: 5,
      prompt: 20000,
      completion: 400,
      cacheHit: 18000,
      cacheMiss: 2000,
      usd: 0.001,
      latencyMs: 4000,
      estimated: false,
    },
    ...overrides,
  });
}

describe("parseUsage", () => {
  it("keeps only aibrain.usage/1 lines and survives a half-written tail", () => {
    const text = [line(), "{\"schema\":\"other\"}", "{broken", ""].join("\n");
    expect(parseUsage(text)).toHaveLength(1);
  });

  it("strips the JSON quotes the mod writes around the task", () => {
    expect(cleanTask('"fäll 10 Bäume"')).toBe("fäll 10 Bäume");
    expect(cleanTask(undefined)).toBe("Aufgabe");
  });
});

describe("toTaskCost", () => {
  it("keeps a missing price as null instead of zero", () => {
    const missing = toTaskCost(JSON.parse(line({ llm: { calls: 2, prompt: 100, completion: 5 } })));
    expect(missing.usd).toBeNull();
    expect(toTaskCost(JSON.parse(line({ llm: { calls: 2, usd: null } }))).usd).toBeNull();
    expect(toTaskCost(JSON.parse(line({ priced: false, llm: { calls: 2, usd: 0.5 } }))).usd).toBeNull();
  });

  it("carries the estimated flag through", () => {
    const cost = toTaskCost(JSON.parse(line({ llm: { calls: 1, usd: 0.5, estimated: true } })));
    expect(cost.estimated).toBe(true);
    expect(fmtCost(cost.usd, cost.estimated)).toBe("≈$0.50");
  });
});

describe("taskCosts", () => {
  it("counts a task that appears twice (two server dirs) once, preferring the priced line", () => {
    const priced = JSON.parse(line());
    const duplicate = JSON.parse(line({ llm: { calls: 1 } }));
    const costs = taskCosts([duplicate, priced]);
    expect(costs).toHaveLength(1);
    expect(costs[0].usd).toBeCloseTo(0.001, 10);
    expect(costs[0].calls).toBe(5);
  });

  it("sorts newest first", () => {
    const older = JSON.parse(line({ task_id: "a", started: "2026-12-08T09:00:00" }));
    const newer = JSON.parse(line({ task_id: "b", started: "2026-12-09T09:00:00" }));
    expect(taskCosts([older, newer]).map((cost) => cost.taskId)).toEqual(["b", "a"]);
  });
});

describe("bucket", () => {
  it("sums priced tasks and counts unpriced ones separately", () => {
    const costs = taskCosts([
      JSON.parse(line({ task_id: "a", llm: { calls: 5, prompt: 20000, cacheHit: 18000, completion: 400, usd: 0.001 } })),
      JSON.parse(line({ task_id: "b", llm: { calls: 1, prompt: 100, completion: 5 } })),
    ]);
    const result = bucket(costs);
    expect(result.tasks).toBe(2);
    expect(result.unpriced).toBe(1);
    expect(result.usd).toBeCloseTo(0.001, 10);
    expect(result.calls).toBe(6);
    expect(result.prompt).toBe(20100);
    expect(result.playSeconds).toBe(20);
    expect(result.usdPerPlayHour).toBeCloseTo(0.18, 10);
  });

  it("reports null per play hour when nothing ran", () => {
    expect(bucket([]).usdPerPlayHour).toBeNull();
  });
});

describe("report", () => {
  const now = new Date("2026-12-09T12:00:00").getTime();

  it("separates today from the window and drops older lines", () => {
    const lines = parseUsage(
      [
        line({ task_id: "today", started: "2026-12-09T09:00:00" }),
        line({ task_id: "yesterday", started: "2026-12-08T23:00:00" }),
        line({ task_id: "old", started: "2026-11-20T09:00:00" }),
      ].join("\n"),
    );
    const result = report(lines, now, 7);
    expect(result.today.tasks).toBe(1);
    expect(result.window.tasks).toBe(2);
    expect(result.tasks.map((task) => task.taskId)).toEqual(["today", "yesterday"]);
    expect(result.days).toBe(7);
  });

  it("clamps the window to 1–30 days", () => {
    expect(report([], now, 0).days).toBe(1);
    expect(report([], now, 90).days).toBe(30);
  });

  it("groups by model and role and marks whether a price is configured", () => {
    const result = report(
      parseUsage([line({ task_id: "a" }), line({ task_id: "b", role: "farmer", model: "deepseek-chat" })].join("\n")),
      now,
      7,
    );
    expect(result.byModel["deepseek-flash"]?.tasks).toBe(1);
    expect(result.byModel["deepseek-chat"]?.tasks).toBe(1);
    expect(result.byRole["farmer"]?.tasks).toBe(1);
    expect(result.price.configured).toBe(true);
    expect(result.price.currency).toBe("USD");
  });

  it("uses local calendar days, so a midnight line lands in the right day", () => {
    const midnight = new Date(2026, 11, 9, 0, 5).getTime();
    expect(startOfDay(midnight)).toBe(new Date(2026, 11, 9, 0, 0).getTime());
    const lines = parseUsage(line({ task_id: "m", started: "2026-12-09T00:05:00" }));
    expect(report(lines, now, 7).today.tasks).toBe(1);
  });
});
