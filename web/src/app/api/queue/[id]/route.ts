import { connection } from "next/server";

import { appendAudit, shortIp } from "@/lib/audit";
import { guard } from "@/lib/guard";
import { targetFor } from "@/lib/live-target";
import { clientIp } from "@/lib/ratelimit";
import { rconWith } from "@/lib/rcon";

const ID_PATTERN = /^[A-Za-z0-9_-]{1,40}$/;

export async function DELETE(request: Request, context: { params: Promise<{ id: string }> }) {
  const { id } = await context.params;
  const denied = guard(request, "command", { route: "/api/queue", action: "queue.remove", audit: true, target: id.slice(0, 40) });
  if (denied) return denied;

  const audit = (outcome: string, status: number, detail?: string) =>
    appendAudit({
      actor: "operator",
      action: "queue.remove",
      route: "/api/queue",
      outcome,
      status,
      target: id.slice(0, 40),
      ip: shortIp(clientIp(request)),
      ...(detail ? { detail: detail.slice(0, 160) } : {}),
    });

  if (!ID_PATTERN.test(id)) {
    audit("denied", 400, "bad id");
    return Response.json({ ok: false, error: "bad_id" }, { status: 400, headers: { "cache-control": "no-store" } });
  }
  await connection();
  const resolved = targetFor(request);
  if (!resolved) {
    return Response.json({ ok: false, error: "rcon_not_configured" }, { status: 503, headers: { "cache-control": "no-store" } });
  }

  try {
    const raw = await rconWith(resolved.target, `aibrain queue remove ${id}`, 8000);
    const parsed = JSON.parse(raw) as { removed?: boolean; ok?: boolean; queue?: unknown[] };
    const removed = parsed.removed ?? parsed.ok ?? false;
    audit(removed ? "ok" : "not_found", removed ? 200 : 404);
    return Response.json(
      { ok: removed, queue: parsed.queue ?? [] },
      { status: removed ? 200 : 404, headers: { "cache-control": "no-store" } },
    );
  } catch (error) {
    audit("error", 502, error instanceof Error ? error.message : String(error));
    return Response.json(
      { ok: false, error: "queue_unavailable", detail: error instanceof Error ? error.message : String(error) },
      { status: 502, headers: { "cache-control": "no-store" } },
    );
  }
}
