import { connection } from "next/server";

import { guardRead } from "@/lib/guard";
import { targetFor } from "@/lib/live-target";
import { rconWith } from "@/lib/rcon";

/**
 * WEB-3 AC5: the task history comes from the mod (`aibrain history`), which
 * tails `usage.jsonl` — the same file the ledger writes. No browser storage,
 * no second source: a page reload and a server restart show the same rows.
 */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/history", "history");
  if (denied) return denied;
  await connection();

  const limit = Math.min(Math.max(Number(new URL(request.url).searchParams.get("limit") ?? 20) || 20, 1), 50);
  const resolved = targetFor(request);
  if (!resolved) {
    return Response.json(
      { ok: false, error: "rcon_not_configured", detail: "Kein Server verbunden." },
      { status: 503, headers: { "cache-control": "no-store" } },
    );
  }

  try {
    const raw = await rconWith(resolved.target, `aibrain history ${limit}`, 8000);
    const parsed = JSON.parse(raw) as { tasks?: unknown[] };
    const tasks = Array.isArray(parsed.tasks) ? parsed.tasks : [];
    return Response.json(
      { ok: true, source: resolved.source, tasks },
      { headers: { "cache-control": "no-store" } },
    );
  } catch (error) {
    // A server with an older mod answers "Incorrect argument" instead of JSON;
    // say so in plain words instead of pretending the history is empty.
    return Response.json(
      {
        ok: false,
        error: "history_unavailable",
        detail: error instanceof Error ? error.message : String(error),
      },
      { status: 502, headers: { "cache-control": "no-store" } },
    );
  }
}
