import { connection } from "next/server";

import { currentTask, readTaskPlan, resolveRun } from "@/lib/agent-run";
import { guard, throttle } from "@/lib/guard";
import { getInstance } from "@/lib/instances";
import { ALLROUNDER, loadRoles } from "@/lib/roles";

/**
 * Detail einer Agenten-Instanz: hier — und nur hier — stehen Server-Adresse
 * und Spezialisierung samt Werkzeugen, dazu der Live-Zustand, wenn sie läuft.
 */

const PORT = Number(process.env.AIBRAIN_CLIENT_PORT ?? 18799);

type RoleInfo = {
  id: string;
  displayName: string;
  icon: string;
  priceTier: string;
  capabilities: { can: string[]; cannot: string[] };
  tools: string[];
  skills: string[];
  limits: { maxSteps: number };
};

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

async function roleInfo(roleId: string): Promise<RoleInfo> {
  if (roleId === ALLROUNDER) {
    return {
      id: ALLROUNDER,
      displayName: "Alleskönner",
      icon: "",
      priceTier: "allrounder",
      capabilities: { can: ["alle registrierten Werkzeuge"], cannot: [] },
      tools: [],
      skills: [],
      limits: { maxSteps: 0 },
    };
  }
  const roles = await loadRoles();
  const found = roles.find((role) => role.id === roleId);
  if (!found) {
    return {
      id: roleId, displayName: roleId, icon: "", priceTier: "specialist",
      capabilities: { can: [], cannot: [] }, tools: [], skills: [], limits: { maxSteps: 0 },
    };
  }
  return {
    id: found.id, displayName: found.displayName, icon: found.icon, priceTier: found.priceTier,
    capabilities: found.capabilities, tools: found.tools, skills: found.skills, limits: found.limits,
  };
}

async function liveState(): Promise<{ reachable: boolean; state?: Record<string, unknown>; inventory?: Record<string, number> }> {
  try {
    const res = await fetch(`http://127.0.0.1:${PORT}/state`, { cache: "no-store", signal: AbortSignal.timeout(2000) });
    if (!res.ok) return { reachable: false };
    const state = (await res.json()) as Record<string, unknown>;
    let inventory: Record<string, number> = {};
    try {
      const invRes = await fetch(`http://127.0.0.1:${PORT}/inventory`, { cache: "no-store", signal: AbortSignal.timeout(2000) });
      if (invRes.ok) {
        const inv = (await invRes.json()) as { items?: Record<string, number> };
        inventory = Object.fromEntries(
          Object.entries(inv.items ?? {}).map(([key, value]) => [key.replace(/^minecraft:/, ""), value]),
        );
      }
    } catch {
      /* Inventar optional */
    }
    return { reachable: Boolean(state.inGame), state, inventory };
  } catch {
    return { reachable: false };
  }
}

type Context = { params: Promise<{ id: string }> };

export async function GET(request: Request, { params }: Context) {
  const limited = throttle(request, "read", { route: "/api/instances/:id", action: "instances.read" });
  if (limited) return limited;
  await connection();
  const { id } = await params;
  const instance = getInstance(id);
  if (!instance) return noStore({ ok: false, error: "not_found", detail: "Diesen Agenten gibt es nicht." }, 404);

  const run = resolveRun();
  const task = currentTask(run);
  const info = await roleInfo(instance.role);
  const live = await liveState();
  const running = live.reachable && run?.server === instance.server;
  return noStore({
    ok: true,
    instance: {
      id: instance.id, name: instance.name, server: instance.server, role: instance.role,
      createdAt: instance.createdAt, status: running ? "running" : "stopped",
    },
    role: info,
    run: run ? { server: run.server, account: run.account, startedAt: run.startedAt, mode: run.mode ?? "spawn" } : null,
    task: task
      ? {
          text: task.text,
          status: task.status,
          startedAt: task.startedAt ?? null,
          finishedAt: task.finishedAt ?? null,
          plan: readTaskPlan(task.pid),
        }
      : null,
    queued: run?.queue?.length ?? 0,
    live: running ? { state: live.state ?? null, inventory: live.inventory ?? {} } : null,
  });
}

export async function DELETE(request: Request, { params }: Context) {
  const denied = guard(request, "command", { route: "/api/instances/:id", action: "instance.delete", audit: true });
  if (denied) return denied;
  await connection();
  const { id } = await params;
  const { deleteInstance } = await import("@/lib/instances");
  if (!deleteInstance(id)) return noStore({ ok: false, error: "not_found" }, 404);
  return noStore({ ok: true });
}
