import { connection } from "next/server";

function noStore(body: unknown) {
  return Response.json(body, { headers: { "cache-control": "no-store" } });
}

/**
 * Public, non-secret defaults so the console can prefill the RCON target.
 * The password is never part of this response.
 */
export async function GET() {
  await connection(); // runtime env, not prerendered at build time
  const host = (process.env.AIBRAIN_DEFAULT_RCON_HOST ?? "").trim();
  const port = (process.env.AIBRAIN_DEFAULT_RCON_PORT ?? "").trim();
  const gameHost = (process.env.AIBRAIN_DEFAULT_GAME_HOST ?? "").trim();
  return noStore({
    ok: true,
    host: host || null,
    port: port ? Number(port) : null,
    gameHost: gameHost || null,
  });
}
