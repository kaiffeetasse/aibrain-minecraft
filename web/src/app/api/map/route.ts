import { connection } from "next/server";

import { resolveRun } from "@/lib/agent-run";
import { guardRead } from "@/lib/guard";
import { paletteColors } from "@/lib/map-colors";

/**
 * Top-down map of the loaded world, one block per cell.
 *
 * The mod answers `/map` on the client port: it reads the client's own chunks, so
 * 64x64 columns cost a few milliseconds — the same data over RCON would be 4 000
 * single-block probes and take a minute. This route only guards the access and
 * passes the window through; the grid is small enough to send as JSON.
 */

const CLIENT_PORT = Number(process.env.AIBRAIN_CLIENT_PORT ?? 18799);
const ALLOWED = ["x0", "z0", "w", "h", "ytop", "ybot", "canopy"] as const;

export async function GET(request: Request) {
  await connection();
  const denied = guardRead(request, "/api/map", "status");
  if (denied) return denied;

  const incoming = new URL(request.url).searchParams;
  const query = new URLSearchParams();
  for (const key of ALLOWED) {
    const value = incoming.get(key);
    if (value !== null) query.set(key, value);
  }

  try {
    const port = resolveRun()?.port ?? CLIENT_PORT;
    const response = await fetch(`http://127.0.0.1:${port}/map?${query.toString()}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    const body = await response.text();
    if (response.ok) {
      try {
        const parsed = JSON.parse(body) as { palette?: unknown; colors?: unknown };
        if (Array.isArray(parsed.palette)) {
          parsed.colors = paletteColors(parsed.palette.map((entry) => String(entry)));
          return Response.json(parsed, { status: 200, headers: { "cache-control": "no-store" } });
        }
      } catch {
        /* kein JSON — unverändert durchreichen */
      }
    }
    return new Response(body, {
      status: response.status,
      headers: { "content-type": "application/json", "cache-control": "no-store" },
    });
  } catch {
    // Client läuft nicht (Menü, Neustart, falscher Port) — die Karte erklärt das selbst.
    return Response.json(
      { ok: false, error: "connector_unreachable" },
      { status: 503, headers: { "cache-control": "no-store" } },
    );
  }
}
