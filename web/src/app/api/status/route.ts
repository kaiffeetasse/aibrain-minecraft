import { connection } from "next/server";
import { getBotState } from "@/lib/agent";
import { principalFrom } from "@/lib/auth";
import { guardRead } from "@/lib/guard";
import { rconConfig } from "@/lib/rcon";

export async function GET(request: Request) {
  const denied = guardRead(request, "/api/status", "status");
  if (denied) return denied;
  await connection();
  const state = await getBotState();
  const config = rconConfig();
  // WEB-5 AC6: a viewer sees that RCON is configured, but not the host/port.
  const viewer = principalFrom(request)?.role === "viewer";
  return Response.json(
    {
      ...state,
      rcon: viewer
        ? { host: null, port: null, configured: config.configured }
        : { host: config.host, port: config.port, configured: config.configured },
    },
    { headers: { "cache-control": "no-store" } },
  );
}
