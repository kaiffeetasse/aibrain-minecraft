import { connection } from "next/server";

import { throttle } from "@/lib/guard";
import { ALLROUNDER, loadRoles } from "@/lib/roles";
import { sharedSession } from "@/lib/shared-session";

/**
 * Alle verfügbaren Agenten-Profile (Rollen-Presets) + Live-Zustand des
 * lokalen Client-Agenten. Öffentlich lesbar wie /api/roles: die Presets sind
 * Produktkonfiguration, der Live-Zustand ist nur Position/Inventar.
 */

const PORT = Number(process.env.AIBRAIN_CLIENT_PORT ?? 18799);

type LocalBot = {
  reachable: boolean;
  name?: string | null;
  pos?: number[] | null;
  health?: number | null;
  food?: number | null;
  dimension?: string | null;
  detail?: string | null;
  inventory?: Record<string, number>;
  error?: string;
};

async function localBot(): Promise<LocalBot> {
  try {
    const stateRes = await fetch(`http://127.0.0.1:${PORT}/state`, { cache: "no-store", signal: AbortSignal.timeout(2500) });
    if (!stateRes.ok) return { reachable: false, error: `HTTP ${stateRes.status}` };
    const state = (await stateRes.json()) as {
      name?: string; pos?: number[]; health?: number; food?: number;
      dimension?: string; detail?: string; inGame?: boolean;
    };
    let inventory: Record<string, number> = {};
    try {
      const invRes = await fetch(`http://127.0.0.1:${PORT}/inventory`, { cache: "no-store", signal: AbortSignal.timeout(2500) });
      if (invRes.ok) {
        const inv = (await invRes.json()) as { items?: Record<string, number> };
        inventory = Object.fromEntries(
          Object.entries(inv.items ?? {}).map(([key, value]) => [key.replace(/^minecraft:/, ""), value]),
        );
      }
    } catch {
      /* Inventar ist optional */
    }
    return {
      reachable: Boolean(state.inGame),
      name: state.name ?? null,
      pos: state.pos ?? null,
      health: state.health ?? null,
      food: state.food ?? null,
      dimension: state.dimension ?? null,
      detail: state.detail ?? null,
      inventory,
    };
  } catch (error) {
    return { reachable: false, error: error instanceof Error ? error.message.slice(0, 120) : "nicht erreichbar" };
  }
}

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

export async function GET(request: Request) {
  const limited = throttle(request, "read", { route: "/api/agents", action: "agents.read" });
  if (limited) return limited;
  await connection();

  const roles = await loadRoles();
  const session = sharedSession();
  return noStore({
    ok: true,
    default: ALLROUNDER,
    roles: [
      {
        id: ALLROUNDER,
        displayName: "Alleskönner",
        icon: "✳︎",
        priceTier: "allrounder",
        capabilities: { can: ["alle registrierten Tools"], cannot: [] },
        skills: [],
        tools: [],
        limits: { maxSteps: 0 },
      },
      ...roles.map((role) => ({
        id: role.id,
        displayName: role.displayName,
        icon: role.icon,
        priceTier: role.priceTier,
        tools: role.tools,
        skills: role.skills,
        capabilities: role.capabilities,
        limits: role.limits,
      })),
    ],
    instance: {
      server: session.server || null,
      account: session.account || null,
      note: session.note ?? null,
      startedAt: session.startedAt ?? null,
      bot: await localBot(),
    },
  });
}
