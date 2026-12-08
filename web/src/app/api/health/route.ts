import { connection } from "next/server";

import { rconConfig } from "@/lib/rcon";

/**
 * Liveness/config probe for the container health check (no secrets, no RCON).
 * `tokenConfigured: false` means the console is locked (fail closed) until the
 * operator sets AIBRAIN_WEB_TOKEN.
 */
export async function GET() {
  // Never prerender: the flags depend on the runtime environment (build-time
  // values would freeze `tokenConfigured: false` into the container image).
  await connection();
  const rcon = rconConfig();
  return Response.json(
    {
      ok: true,
      tokenConfigured: (process.env.AIBRAIN_WEB_TOKEN ?? "").trim().length > 0,
      rconConfigured: rcon.configured,
      allowPrivateTargets: process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS === "1",
    },
    { headers: { "cache-control": "no-store" } },
  );
}
