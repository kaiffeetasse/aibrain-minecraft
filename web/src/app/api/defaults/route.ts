import { connection } from "next/server";

import { throttle } from "@/lib/guard";

function noStore(body: unknown) {
  return Response.json(body, { headers: { "cache-control": "no-store" } });
}

/**
 * Public, non-secret defaults so the console can prefill the RCON target.
 * The password is never part of this response.
 */
export async function GET(request: Request) {
  // Public by design (no token before login), but still rate limited.
  const limited = throttle(request, "read", { route: "/api/defaults", action: "defaults" });
  if (limited) return limited;
  await connection(); // runtime env, not prerendered at build time
  const host = (process.env.AIBRAIN_DEFAULT_RCON_HOST ?? "").trim();
  const port = (process.env.AIBRAIN_DEFAULT_RCON_PORT ?? "").trim();
  const gameHost = (process.env.AIBRAIN_DEFAULT_GAME_HOST ?? "").trim();
  const preset = Boolean(host && port && (process.env.AIBRAIN_DEFAULT_RCON_PASSWORD ?? "").trim());
  return noStore({
    ok: true,
    host: host || null,
    port: port ? Number(port) : null,
    gameHost: gameHost || null,
    preset,
    // Welche Server darf ein Free-Account verbinden? Die Startseite warnt damit
    // schon beim Tippen, statt erst nach dem Klick (Tester-Befund 2026-12-10).
    freeHosts: (process.env.AIBRAIN_FREE_HOSTS ?? "")
      .split(",")
      .map((host) => host.trim().toLowerCase())
      .filter(Boolean),
  });
}
