import { connection } from "next/server";
import { getBotState } from "@/lib/agent";
import { rconConfig } from "@/lib/rcon";

export async function GET() {
  await connection();
  const state = await getBotState();
  const config = rconConfig();
  return Response.json(
    { ...state, rcon: { host: config.host, port: config.port, configured: config.configured } },
    { headers: { "cache-control": "no-store" } },
  );
}
