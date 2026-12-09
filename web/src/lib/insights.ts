/**
 * WEB-7 AC5: the console must show the same laboratory numbers as
 * `scripts/bench.py --report`. Re-implementing the aggregation is a risk, so
 * this module mirrors bench.py line by line (Wilson interval, median, variant
 * filter, infra exclusion) and a Vitest case pins it against the numbers the
 * Python report just printed.
 *
 * Two displays come out of one pass:
 *  - per task: n, passed, 95 % Wilson, median LLM calls / tokens / USD / duration
 *  - per run: the cost series for the chart (only runs with telemetry)
 */
export type RunUsage = {
  llm?: { calls?: number; prompt?: number; completion?: number; usd?: number };
  duration_ms?: number;
};

export type RunLine = {
  id?: string;
  kind?: string;
  variant?: string;
  control?: boolean | null;
  infra?: string | null;
  passed?: boolean;
  duration_s?: number;
  ts?: string;
  usage?: RunUsage | null;
};

export type TaskRow = {
  id: string;
  n: number;
  passed: number;
  share: number;
  low: number;
  high: number;
  calls: number;
  tokens: number;
  usd: number;
  durationS: number;
  infra: number;
};

export type RunPoint = {
  ts: string;
  id: string;
  variant: string;
  passed: boolean;
  usd: number;
  calls: number;
  durationS: number;
};

const BENCH_PREFIX = "bench-";

export function wilson(successes: number, n: number, z = 1.96): [number, number, number] {
  if (n === 0) return [0, 0, 0];
  const p = successes / n;
  const denominator = 1 + (z * z) / n;
  const centre = (p + (z * z) / (2 * n)) / denominator;
  const half = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / denominator;
  return [p, Math.max(0, centre - half), Math.min(1, centre + half)];
}

/** statistics.median: even lengths average the two middle values. */
export function median(values: number[]): number {
  if (values.length === 0) return 0;
  const ordered = [...values].sort((a, b) => a - b);
  const mid = Math.floor(ordered.length / 2);
  return ordered.length % 2 === 1 ? ordered[mid] : (ordered[mid - 1] + ordered[mid]) / 2;
}

export function fmtUsd(value: number): string {
  return value && value < 0.0001 ? `~${value.toFixed(4)}` : value.toFixed(4);
}

export function parseRuns(text: string): RunLine[] {
  const runs: RunLine[] = [];
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    try {
      const parsed = JSON.parse(trimmed) as RunLine;
      if (parsed && typeof parsed === "object") runs.push(parsed);
    } catch {
      // A half-written last line must not take the whole view down.
    }
  }
  return runs;
}

/** bench.py: kind == "bench", no negative control, optional variant pin. */
export function benchRuns(runs: RunLine[], variant?: string): RunLine[] {
  return runs.filter(
    (run) => run.kind === "bench" && !run.control && (variant ? run.variant === variant : true),
  );
}

export function summarize(runs: RunLine[], variant?: string): TaskRow[] {
  const selected = benchRuns(runs, variant);
  const byId = new Map<string, RunLine[]>();
  for (const run of selected) {
    if (typeof run.id !== "string" || !run.id.startsWith(BENCH_PREFIX)) continue;
    const key = run.id.slice(BENCH_PREFIX.length);
    const list = byId.get(key) ?? [];
    list.push(run);
    byId.set(key, list);
  }
  const rows: TaskRow[] = [];
  for (const [id, matching] of byId) {
    const valid = matching.filter((run) => !run.infra);
    const infra = matching.length - valid.length;
    if (valid.length === 0) {
      rows.push({ id, n: 0, passed: 0, share: 0, low: 0, high: 0, calls: 0, tokens: 0, usd: 0, durationS: 0, infra });
      continue;
    }
    const passed = valid.filter((run) => run.passed).length;
    const [share, low, high] = wilson(passed, valid.length);
    const usage = valid.map((run) => run.usage).filter((entry): entry is RunUsage => Boolean(entry));
    rows.push({
      id,
      n: valid.length,
      passed,
      share,
      low,
      high,
      calls: median(usage.map((entry) => entry.llm?.calls ?? 0)),
      tokens: median(usage.map((entry) => (entry.llm?.prompt ?? 0) + (entry.llm?.completion ?? 0))),
      usd: median(usage.map((entry) => entry.llm?.usd ?? 0)),
      durationS: median(valid.map((run) => run.duration_s ?? 0)),
      infra,
    });
  }
  return rows.sort((a, b) => a.id.localeCompare(b.id));
}

/**
 * Chart series: only the latest runs, oldest first. Control runs and bench
 * entries without telemetry would draw false zero-cost bars, so both are out.
 */
export function costSeries(runs: RunLine[], limit = 40): RunPoint[] {
  const points = benchRuns(runs)
    .filter((run) => run.usage && typeof run.id === "string" && run.ts)
    .map((run) => ({
      ts: run.ts as string,
      id: (run.id as string).replace(BENCH_PREFIX, ""),
      variant: run.variant ?? "—",
      passed: Boolean(run.passed),
      usd: run.usage?.llm?.usd ?? 0,
      calls: run.usage?.llm?.calls ?? 0,
      durationS: run.duration_s ?? 0,
    }));
  points.sort((a, b) => a.ts.localeCompare(b.ts));
  return points.slice(-limit);
}
