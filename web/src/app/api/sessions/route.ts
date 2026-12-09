import { connection } from "next/server";

import { appendAudit, denialDetail } from "@/lib/audit";
import { guard, guardRead } from "@/lib/guard";
import { ManagerError, createClient, listClients } from "@/lib/manager";
import { assertAllowedTarget, parseCreateSession, sessionView } from "@/lib/sessions";
import { TargetError } from "@/lib/targets";


function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function managerFailure(error: unknown) {
  if (error instanceof ManagerError) {
    const status = error.code === "not_found" ? 404 : error.status || 502;
    return noStore({ ok: false, error: error.code, detail: error.message }, status);
  }
  return noStore({ ok: false, error: "manager_error", detail: error instanceof Error ? error.message : String(error) }, 502);
}

/** WEB-2 M2: the session list comes from the client manager (WEB-1). */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/sessions", "sessions.read");
  if (denied) return denied;
  await connection();
  try {
    const clients = await listClients();
    return noStore({ ok: true, sessions: clients.map(sessionView) });
  } catch (error) {
    return managerFailure(error);
  }
}

export async function POST(request: Request) {
  const denied = guard(request, "sessions-create", {
    route: "/api/sessions",
    action: "sessions.create",
    audit: true,
  });
  if (denied) return denied;
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return noStore({ ok: false, error: "invalid_json" }, 400);
  }
  const parsed = parseCreateSession(body);
  if (!parsed.ok) {
    return noStore({ ok: false, error: parsed.error }, 400);
  }
  try {
    await assertAllowedTarget(parsed.value.server);
  } catch (error) {
    const code = error instanceof TargetError ? error.code : "dns_failed";
    appendAudit({
      actor: "web-console",
      action: "session.create_denied",
      server: parsed.value.server,
      username: parsed.value.username,
      error: code,
      ip: denialDetail(request),
    });
    if (error instanceof TargetError) {
      return noStore({ ok: false, error: error.code, detail: error.message }, error.code === "target_not_allowed" ? 403 : 400);
    }
    return noStore({ ok: false, error: "dns_failed", detail: error instanceof Error ? error.message : String(error) }, 400);
  }
  try {
    const client = await createClient({
      server: parsed.value.server,
      username: parsed.value.username,
      memory: parsed.value.memory,
      label: parsed.value.label,
    });
    appendAudit({
      actor: "web-console",
      action: "session.create",
      id: client.id,
      server: client.server,
      username: client.username,
      // explicit consent is the operator's statement that they may place a bot here
      consent: true,
      gate: "web-token",
      ip: denialDetail(request),
    });
    return noStore({ ok: true, session: sessionView(client) }, 201);
  } catch (error) {
    const code = error instanceof ManagerError ? error.code : "manager_error";
    appendAudit({
      actor: "web-console",
      action: "session.create_denied",
      server: parsed.value.server,
      username: parsed.value.username,
      error: code,
      ip: denialDetail(request),
    });
    return managerFailure(error);
  }
}
