import { readFile } from "node:fs/promises";
import path from "node:path";
import { connection } from "next/server";

import { guardRead } from "@/lib/guard";
import { costSeries, parseRuns, summarize } from "@/lib/insights";

/**
 * Same resolution as AIBRAIN_USAGE_FILE in lib/accounts: an explicit
 * AIBRAIN_RUNS_FILE wins, otherwise runs.jsonl sits next to the usage ledger
 * (both live in `<repo>/state/`). Deriving from the ledger avoids guessing the
 * repo root from `process.cwd()`, which is `/home/kai` under systemd.
 */
export function runsFile(): string {
  const configured = process.env.AIBRAIN_RUNS_FILE?.trim();
  if (configured) return path.resolve(configured);
  const usage = process.env.AIBRAIN_USAGE_FILE?.trim();
  const ledger = usage ? path.resolve(usage) : path.join(process.cwd(), "..", "state", "usage.jsonl");
  return path.join(path.dirname(ledger), "runs.jsonl");
}

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * WEB-7 AC5: laboratory numbers for the "Läufe" screen. Values are computed
 * exactly like `scripts/bench.py --report` (variant A by default) so a reader
 * can compare both without translating between two definitions.
 */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/insights", "insights");
  if (denied) return denied;
  await connection();
  const url = new URL(request.url);
  const variant = url.searchParams.get("variant") ?? "A";
  let text: string;
  try {
    text = await readFile(runsFile(), "utf8");
  } catch {
    // K5 (Tester 2026-12-10): kein Dateipfad im Klartext — der gehört ins Log.
    console.warn(`[insights] failed to read ${runsFile()}`);
    return noStore(
      {
        ok: false,
        error: "runs_unavailable",
        detail: "Es liegen noch keine Laufdaten vor — das Labor ist auf diesem Server noch nie gelaufen.",
      },
      503,
    );
  }
  const runs = parseRuns(text);
  const rows = summarize(runs, variant);
  const available = [
    ...new Set(runs.filter((run) => run.kind === "bench" && run.variant).map((run) => run.variant as string)),
  ];
  return noStore({
    ok: true,
    variant,
    variants: available.sort(),
    source: "state/runs.jsonl",
    rows,
    series: costSeries(runs),
  });
}
