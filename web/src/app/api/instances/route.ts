import { connection } from "next/server";

import { readRun } from "@/lib/agent-run";
import { appendAudit, shortIp } from "@/lib/audit";
import { parseEntryAddress } from "@/lib/entry";
import { guard, throttle } from "@/lib/guard";
import { createInstance, loadInstances } from "@/lib/instances";
import { savedAccount } from "@/lib/msauth";
import { clientIp } from "@/lib/ratelimit";
import { ALLROUNDER, roleById } from "@/lib/roles";

/**
 * Agenten-Instanzen: Liste (nur Name + Status — Server und Spezialisierung
 * stehen bewusst nur in der Detailansicht) und Anlegen einer neuen Instanz.
 */

const PORT = Number(process.env.AIBRAIN_CLIENT_PORT ?? 18799);

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

async function clientAlive(): Promise<boolean> {
  try {
    const res = await fetch(`http://127.0.0.1:${PORT}/state`, { cache: "no-store", signal: AbortSignal.timeout(2000) });
    return res.ok;
  } catch {
    return false;
  }
}

export async function GET(request: Request) {
  const limited = throttle(request, "read", { route: "/api/instances", action: "instances.read" });
  if (limited) return limited;
  await connection();
  const run = readRun();
  const alive = await clientAlive();
  const instances = loadInstances().map((instance) => ({
    id: instance.id,
    name: instance.name,
    status: alive && run?.server === instance.server ? "running" : "stopped",
  }));
  return noStore({ ok: true, instances });
}

export async function POST(request: Request) {
  const denied = guard(request, "command", { route: "/api/instances", action: "instance.create", audit: true });
  if (denied) return denied;
  await connection();

  let body: { server?: unknown; role?: unknown; name?: unknown };
  try {
    body = (await request.json()) as typeof body;
  } catch {
    return noStore({ ok: false, error: "invalid_json" }, 400);
  }

  const parsed = parseEntryAddress(typeof body.server === "string" ? body.server.trim() : "");
  if (!parsed.ok) {
    return noStore({ ok: false, error: parsed.error, detail: "Die Server-Adresse sieht nicht richtig aus. Beispiel: mc.example.com oder 1.2.3.4:25565." }, 400);
  }

  const role = typeof body.role === "string" && body.role.trim() ? body.role.trim() : ALLROUNDER;
  if (role !== ALLROUNDER && !(await roleById(role))) {
    return noStore({ ok: false, error: "unknown_role", detail: `Spezialisierung '${role}' ist unbekannt.` }, 400);
  }

  const account = savedAccount();
  const wantedName = typeof body.name === "string" && body.name.trim() ? body.name.trim().slice(0, 32) : null;
  const name = wantedName ?? account?.name ?? "SuperAnii";

  const instance = createInstance({ name, server: parsed.value.address, role });
  appendAudit({
    actor: "operator",
    action: "instance.create",
    route: "/api/instances",
    outcome: "ok",
    status: 200,
    ip: shortIp(clientIp(request)),
    target: `${parsed.value.address} (${role})`,
  });
  return noStore({ ok: true, instance: { id: instance.id, name: instance.name } });
}
