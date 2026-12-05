import { isAllowedCommand } from "@/lib/agent";
import { rcon, rconConfig } from "@/lib/rcon";

export async function POST(request: Request) {
  const expected = process.env.AIBRAIN_WEB_TOKEN ?? "";
  if (expected) {
    const provided = request.headers.get("x-aibrain-token") ?? "";
    if (provided !== expected) {
      return Response.json({ ok: false, error: "unauthorized" }, { status: 401 });
    }
  }

  const body = (await request.json().catch(() => null)) as { command?: unknown } | null;
  const command = typeof body?.command === "string" ? body.command.trim() : "";
  if (!command) {
    return Response.json({ ok: false, error: "missing command" }, { status: 400 });
  }
  if (!isAllowedCommand(command)) {
    return Response.json({ ok: false, error: "command not allowed" }, { status: 400 });
  }
  if (!rconConfig().configured) {
    return Response.json({ ok: false, error: "RCON password not configured on the server" }, { status: 503 });
  }

  try {
    const output = await rcon(command);
    return Response.json({ ok: true, command, output }, { headers: { "cache-control": "no-store" } });
  } catch (error) {
    return Response.json(
      { ok: false, error: error instanceof Error ? error.message : String(error) },
      { status: 502 },
    );
  }
}
