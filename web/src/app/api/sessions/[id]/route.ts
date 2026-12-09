import { connection } from "next/server";

import { appendAudit, denialDetail } from "@/lib/audit";
import { guard, guardRead } from "@/lib/guard";
import { ManagerError, getClient, stopClient } from "@/lib/manager";
import { sessionView } from "@/lib/sessions";


function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

type Context = { params: Promise<{ id: string }> };

function managerFailure(error: unknown) {
  if (error instanceof ManagerError) {
    return noStore({ ok: false, error: error.code, detail: error.message }, error.status || 502);
  }
  return noStore({ ok: false, error: "manager_error", detail: error instanceof Error ? error.message : String(error) }, 502);
}

export async function GET(request: Request, { params }: Context) {
  const denied = guardRead(request, "/api/sessions/:id", "sessions.read");
  if (denied) return denied;
  await connection();
  const { id } = await params;
  try {
    return noStore({ ok: true, session: sessionView(await getClient(id)) });
  } catch (error) {
    return managerFailure(error);
  }
}

export async function DELETE(request: Request, { params }: Context) {
  const denied = guard(request, "command", { route: "/api/sessions/:id", action: "session.stop", audit: true });
  if (denied) return denied;
  await connection();
  const { id } = await params;
  try {
    await stopClient(id);
    appendAudit({ actor: "web-console", action: "session.stop", id, gate: "web-token", ip: denialDetail(request) });
    return noStore({ ok: true, status: "stopping" }, 202);
  } catch (error) {
    return managerFailure(error);
  }
}
