import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

import { costSeries, fmtUsd, median, parseRuns, summarize, wilson } from "../insights";

describe("wilson interval", () => {
  it("matches the numbers printed by bench.py (5/5 -> 57–100 %)", () => {
    const [share, low, high] = wilson(5, 5);
    expect(share).toBe(1);
    expect(Math.round(low * 100)).toBe(57);
    expect(Math.round(high * 100)).toBe(100);
  });

  it("matches 4/5 -> 38–96 %", () => {
    const [share, low, high] = wilson(4, 5);
    expect(share).toBeCloseTo(0.8, 10);
    expect(Math.round(low * 100)).toBe(38);
    expect(Math.round(high * 100)).toBe(96);
  });

  it("is zero for an empty sample", () => {
    expect(wilson(0, 0)).toEqual([0, 0, 0]);
  });
});

describe("median", () => {
  it("averages the middle pair like statistics.median", () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([4, 1, 3, 2])).toBe(2.5);
    expect(median([])).toBe(0);
  });

  it("formats small costs the way bench.py does", () => {
    expect(fmtUsd(0.00004)).toBe("~0.0000");
    expect(fmtUsd(0.0022)).toBe("0.0022");
  });
});

describe("summarize", () => {
  const runs = parseRuns(
    [
      { id: "bench-T1", kind: "bench", variant: "A", passed: true, usage: { llm: { calls: 4, prompt: 100, completion: 20, usd: 0.002 } }, duration_s: 10 },
      { id: "bench-T1", kind: "bench", variant: "A", passed: false, usage: { llm: { calls: 8, prompt: 300, completion: 40, usd: 0.004 } }, duration_s: 20 },
      { id: "bench-T1", kind: "bench", variant: "A", passed: true, infra: "server died", usage: null, duration_s: 5 },
      { id: "bench-T1", kind: "bench", variant: "B", passed: true, usage: { llm: { calls: 1, prompt: 1, completion: 1, usd: 0.001 } }, duration_s: 3 },
      { id: "bench-T1", kind: "bench", variant: "A", control: true, passed: false, usage: { llm: { calls: 0, usd: 0 } } },
      { id: "not-bench", kind: "bench", variant: "A", passed: true },
    ]
      .map((run) => JSON.stringify(run))
      .join("\n"),
  );

  it("filters by variant, drops control runs and counts infra separately", () => {
    const [row] = summarize(runs, "A");
    expect(row.id).toBe("T1");
    expect(row.n).toBe(2);
    expect(row.passed).toBe(1);
    expect(row.infra).toBe(1);
    expect(row.calls).toBe(6);
    expect(row.tokens).toBe(230);
    expect(row.usd).toBeCloseTo(0.003, 10);
    expect(row.durationS).toBe(15);
  });

  it("keeps every variant when no filter is given", () => {
    const [row] = summarize(runs);
    expect(row.n).toBe(3);
    expect(row.passed).toBe(2);
  });

  it("survives a truncated last line", () => {
    expect(parseRuns('{"id":"bench-X"}\n{"id":"brok')).toHaveLength(1);
  });
});

describe("live parity with scripts/bench.py --report", () => {
  const file = path.join(process.cwd(), "..", "state", "runs.jsonl");
  const maybe = existsSync(file) ? it : it.skip;
  maybe("reproduces the eight report rows exactly", () => {
    const rows = summarize(parseRuns(readFileSync(file, "utf8")), "A");
    const byId = new Map(rows.map((row) => [row.id, row]));
    const expected: Record<string, [number, string, number, number, number, number]> = {
      "B1-wood-10": [5, "5/5", 9, 72233, 0.0022, 80],
      "B2-stone-10": [5, "4/5", 17, 148584, 0.0039, 190],
      "B3-wooden-pickaxe": [5, "4/5", 16, 120388, 0.0039, 50],
      "B4-kill-zombie": [5, "5/5", 6, 42373, 0.0017, 30],
      "B5-sand-8": [5, "4/5", 9, 68452, 0.0020, 90],
      "B6-torches-8": [5, "5/5", 32, 305107, 0.0069, 120],
      "B7-wood-under-attack": [5, "4/5", 9, 67747, 0.0030, 90],
      "B8-stone-pickaxe": [5, "5/5", 57, 622927, 0.0437, 210],
    };
    for (const [id, [n, passed, calls, tokens, usd, duration]] of Object.entries(expected)) {
      const row = byId.get(id);
      expect(row, id).toBeDefined();
      expect(row?.n, id).toBe(n);
      expect(`${row?.passed}/${row?.n}`, id).toBe(passed);
      expect(row?.calls, id).toBe(calls);
      expect(row?.tokens, id).toBe(tokens);
      expect(fmtUsd(row?.usd ?? -1), id).toBe(usd.toFixed(4));
      expect(Math.round(row?.durationS ?? -1), id).toBe(duration);
    }
    expect(byId.get("B1-wood-10")?.infra).toBe(2);
    expect(byId.get("B6-torches-8")?.infra).toBe(1);
  });

  maybe("builds a chronological cost series without control runs", () => {
    const points = costSeries(parseRuns(readFileSync(file, "utf8")));
    expect(points.length).toBeGreaterThan(0);
    expect(points.length).toBeLessThanOrEqual(40);
    for (let index = 1; index < points.length; index += 1) {
      expect(points[index].ts >= points[index - 1].ts).toBe(true);
    }
  });
});
