import { readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { connection } from "next/server";

import { guardRead } from "@/lib/guard";
import { parseUsage, report } from "@/lib/costs";

/**
 * WEB-6 6b: cost totals for the "Läufe" screen.
 *
 * Source is the mod telemetry (`aibrain.usage/1`), not the web ledger: only the
 * telemetry knows tokens and USD. Where it lives depends on the server, so the
 * default is "every local server directory next to the repo's state/", and
 * `AIBRAIN_TELEMETRY_FILE` (colon-separated) overrides that list explicitly.
 */
function ledgerFile(): string {
  const configured = process.env.AIBRAIN_USAGE_FILE?.trim();
  return configured ? path.resolve(configured) : path.join(process.cwd(), "..", "state", "usage.jsonl");
}

export async function telemetryFiles(): Promise<string[]> {
  const configured = (process.env.AIBRAIN_TELEMETRY_FILE ?? "")
    .split(":")
    .map((entry) => entry.trim())
    .filter(Boolean);
  if (configured.length) return configured.map((entry) => path.resolve(entry));

  // state/usage.jsonl -> repo root
  const root = path.dirname(path.dirname(ledgerFile()));
  const files: string[] = [];
  let entries: string[] = [];
  try {
    entries = await readdir(root);
  } catch {
    return files;
  }
  for (const entry of entries.sort()) {
    files.push(path.join(root, entry, "config", "aibrain", "telemetry", "usage.jsonl"));
  }
  return files;
}

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

export async function GET(request: Request) {
  const denied = guardRead(request, "/api/costs", "costs");
  if (denied) return denied;
  await connection();

  const url = new URL(request.url);
  const requested = Number(url.searchParams.get("days") ?? "7");
  const days = Number.isFinite(requested) ? Math.min(30, Math.max(1, Math.trunc(requested))) : 7;

  const candidates = await telemetryFiles();
  const readable: string[] = [];
  const lines: ReturnType<typeof parseUsage> = [];
  for (const file of candidates) {
    try {
      const text = await readFile(file, "utf8");
      readable.push(file);
      lines.push(...parseUsage(text));
    } catch {
      // Not every server directory has telemetry yet; that is not an error.
    }
  }

  return noStore({
    ok: true,
    files: readable,
    missing: candidates.length - readable.length,
    ...report(lines, Date.now(), days),
  });
}
