import { connection } from "next/server";

import { requireAuth } from "@/lib/auth";
import { ManagerError, managerFetch } from "@/lib/manager";


function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

type Context = { params: Promise<{ id: string }> };

type TaskBody = { action?: string; x?: unknown; y?: unknown; z?: unknown; item?: unknown };

function coord(value: unknown): number | null {
  const number = typeof value === "number" ? value : Number(value);
  return Number.isFinite(number) && Math.abs(number) <= 30_000_000 ? Math.round(number) : null;
}

/**
 * WEB-2 M2: direct connector commands. The LLM/brain path (`aibrain task` over
 * RCON) follows once the connector owns the body (WEB-1 D2-B); until then the
 * console offers the deterministic commands the client already speaks.
 */
export async function POST(request: Request, { params }: Context) {
  const denied = requireAuth(request);
  if (denied) return denied;
  await connection();
  const { id } = await params;
  let body: TaskBody;
  try {
    body = (await request.json()) as TaskBody;
  } catch {
    return noStore({ ok: false, error: "invalid_json" }, 400);
  }
  const action = typeof body.action === "string" ? body.action : "";
  try {
    if (action === "stop") {
      await managerFetch(`/clients/${encodeURIComponent(id)}/api/stop`);
      return noStore({ ok: true, started: "stop" }, 202);
    }
    if (action === "goto") {
      const x = coord(body.x);
      const y = coord(body.y);
      const z = coord(body.z);
      if (x === null || y === null || z === null) return noStore({ ok: false, error: "invalid_coordinates" }, 400);
      await managerFetch(`/clients/${encodeURIComponent(id)}/api/goto?x=${x}&y=${y}&z=${z}`);
      return noStore({ ok: true, started: "goto" }, 202);
    }
    if (action === "mine" || action === "place") {
      const x = coord(body.x);
      const y = coord(body.y);
      const z = coord(body.z);
      if (x === null || y === null || z === null) return noStore({ ok: false, error: "invalid_coordinates" }, 400);
      const item = typeof body.item === "string" && /^[a-z0-9_:]{1,64}$/.test(body.item) ? `&item=${body.item}` : "";
      await managerFetch(`/clients/${encodeURIComponent(id)}/api/${action}?x=${x}&y=${y}&z=${z}${item}`);
      return noStore({ ok: true, started: action }, 202);
    }
    return noStore({ ok: false, error: "invalid_action" }, 400);
  } catch (error) {
    if (error instanceof ManagerError) {
      return noStore({ ok: false, error: error.code, detail: error.message }, error.status || 502);
    }
    return noStore({ ok: false, error: "manager_error", detail: error instanceof Error ? error.message : String(error) }, 502);
  }
}
