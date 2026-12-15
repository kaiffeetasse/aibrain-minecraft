import { connection } from "next/server";

import { appendAudit, shortIp } from "@/lib/audit";
import { guard, guardRead } from "@/lib/guard";
import { MEMORY_MAX_CHARS, readMemory, writeMemory } from "@/lib/memory";
import { clientIp } from "@/lib/ratelimit";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/** Gedächtnis des Agenten (Präferenzen des Spielers) lesen. */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/memory", "memory.read");
  if (denied) return denied;
  await connection();
  return noStore({ ok: true, ...readMemory() });
}

/** Gedächtnis speichern — gilt ab der nächsten Aufgabe. */
export async function PUT(request: Request) {
  const denied = guard(request, "command", { route: "/api/memory", action: "memory.write", audit: true });
  if (denied) return denied;
  await connection();
  const body = (await request.json().catch(() => null)) as { text?: unknown } | null;
  if (!body || typeof body.text !== "string") {
    return noStore({ ok: false, error: "invalid_json", detail: "Erwarte { text: string }." }, 400);
  }
  const saved = writeMemory(body.text);
  appendAudit({
    actor: "operator",
    action: "memory.write",
    route: "/api/memory",
    outcome: "ok",
    status: 200,
    ip: shortIp(clientIp(request)),
    target: `${saved.text.length} Zeichen`,
  });
  return noStore({ ok: true, ...saved, maxChars: MEMORY_MAX_CHARS });
}
