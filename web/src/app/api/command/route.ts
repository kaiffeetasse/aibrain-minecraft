import { appendAudit, redact, shortIp } from "@/lib/audit";
import { isAllowedCommand } from "@/lib/agent";
import { guard } from "@/lib/guard";
import { clientIp } from "@/lib/ratelimit";
import { rcon, rconConfig } from "@/lib/rcon";

export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as { command?: unknown } | null;
  const command = typeof body?.command === "string" ? body.command.trim() : "";
  const denied = guard(request, "command", {
    route: "/api/command",
    action: "command",
    audit: true,
    ...(command ? { target: redact(command) } : {}),
  });
  if (denied) return denied;

  const audit = (outcome: string, status: number, detail?: string) =>
    appendAudit({
      actor: "operator",
      action: "command",
      route: "/api/command",
      outcome,
      status,
      target: redact(command),
      ip: shortIp(clientIp(request)),
      ...(detail ? { detail: redact(detail, 160) } : {}),
    });

  if (!command) {
    audit("error", 400, "missing command");
    return Response.json({ ok: false, error: "missing command" }, { status: 400 });
  }
  if (!isAllowedCommand(command)) {
    audit("denied", 400, "command not allowed");
    return Response.json({ ok: false, error: "command not allowed" }, { status: 400 });
  }
  if (!rconConfig().configured) {
    audit("error", 503, "rcon not configured");
    return Response.json({ ok: false, error: "RCON password not configured on the server" }, { status: 503 });
  }

  try {
    const output = await rcon(command);
    audit("ok", 200);
    return Response.json({ ok: true, command, output }, { headers: { "cache-control": "no-store" } });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    audit("error", 502, message);
    return Response.json({ ok: false, error: message }, { status: 502 });
  }
}
