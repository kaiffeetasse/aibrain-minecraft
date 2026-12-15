import { connection } from "next/server";
import { getBotState } from "@/lib/agent";
import { guardRead } from "@/lib/guard";
import { rconConfig } from "@/lib/rcon";

export async function GET(request: Request) {
  const denied = guardRead(request, "/api/status", "status");
  if (denied) return denied;
  await connection();
  const state = await getBotState();
  const config = rconConfig();
  return Response.json(
    {
      ...state,
      rcon: { host: config.host, port: config.port, configured: config.configured },
    },
    { headers: { "cache-control": "no-store" } },
  );
}
