import { connection } from "next/server";

import { guardRead } from "@/lib/guard";
import { targetFor } from "@/lib/live-target";
import { rconWith } from "@/lib/rcon";

/**
 * One-shot `aibrain live` for browsers without a working event stream (no
 * cookie login yet, proxy that buffers SSE). Same JSON as the SSE snapshot, so
 * the tiles, the inventory, the queue and the map show the same data — the
 * fallback is a transport change, not a cheaper screen.
 */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/snapshot", "status");
  if (denied) return denied;
  await connection();

  const resolved = targetFor(request);
  if (!resolved) {
    return Response.json(
      { ok: false, error: "rcon_not_configured", detail: "Kein Server verbunden." },
      { status: 503, headers: { "cache-control": "no-store" } },
    );
  }
  try {
    const snapshot = JSON.parse(await rconWith(resolved.target, "aibrain live", 4000)) as Record<string, unknown>;
    return Response.json(
      { ok: true, source: resolved.source, snapshot },
      { headers: { "cache-control": "no-store" } },
    );
  } catch (error) {
    return Response.json(
      { ok: false, error: "live_unavailable", detail: error instanceof Error ? error.message : String(error) },
      { status: 502, headers: { "cache-control": "no-store" } },
    );
  }
}
