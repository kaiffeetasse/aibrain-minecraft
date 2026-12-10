import { connection } from "next/server";

import { appendAudit, redact, shortIp } from "@/lib/audit";
import { guard, guardRead } from "@/lib/guard";
import { targetFor } from "@/lib/live-target";
import { clientIp } from "@/lib/ratelimit";
import { rconWith } from "@/lib/rcon";

/**
 * WEB-3 AC4: the work queue lives in the mod (CMP-1 `WorkQueue`, persisted in
 * `session.json`), so the web is a thin view over `aibrain queue …`. Adding a
 * job while the agent is busy is the same call as adding it while idle — the
 * mod decides what starts now and what waits.
 */
const TEXT_PATTERN = /^[^;\n]{1,2000}$/;

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function unavailable(error: unknown) {
  return noStore(
    {
      ok: false,
      error: "queue_unavailable",
      detail: error instanceof Error ? error.message : String(error),
    },
    502,
  );
}

export async function GET(request: Request) {
  const denied = guardRead(request, "/api/queue", "queue.read");
  if (denied) return denied;
  await connection();

  const resolved = targetFor(request);
  if (!resolved) return noStore({ ok: false, error: "rcon_not_configured" }, 503);
  try {
    const parsed = JSON.parse(await rconWith(resolved.target, "aibrain queue list", 8000)) as { queue?: unknown[] };
    return noStore({ ok: true, source: resolved.source, queue: Array.isArray(parsed.queue) ? parsed.queue : [] });
  } catch (error) {
    return unavailable(error);
  }
}

export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as { text?: unknown } | null;
  const text = typeof body?.text === "string" ? body.text.trim() : "";
  const denied = guard(request, "command", {
    route: "/api/queue",
    action: "queue.add",
    audit: true,
    ...(text ? { target: redact(text, 120) } : {}),
  });
  if (denied) return denied;

  const audit = (outcome: string, status: number, detail?: string) =>
    appendAudit({
      actor: "operator",
      action: "queue.add",
      route: "/api/queue",
      outcome,
      status,
      ...(detail ? { detail: redact(detail, 160) } : {}),
      ip: shortIp(clientIp(request)),
    });

  if (!TEXT_PATTERN.test(text)) {
    audit("denied", 400, "bad text");
    return noStore({ ok: false, error: "bad_text", detail: "Ein bis 2000 Zeichen, kein Semikolon." }, 400);
  }
  await connection();
  const resolved = targetFor(request);
  if (!resolved) return noStore({ ok: false, error: "rcon_not_configured" }, 503);

  try {
    const raw = await rconWith(resolved.target, `aibrain queue add ${text}`, 8000);
    const parsed = JSON.parse(raw) as { ok?: boolean; job?: unknown; queue?: unknown[]; error?: string };
    if (parsed.ok === false) return noStore({ ok: false, error: parsed.error ?? "queue_rejected" }, 409);
    audit("ok", 201);
    return noStore({ ok: true, job: parsed.job ?? null, queue: parsed.queue ?? [] }, 201);
  } catch (error) {
    audit("error", 502, error instanceof Error ? error.message : String(error));
    return unavailable(error);
  }
}
