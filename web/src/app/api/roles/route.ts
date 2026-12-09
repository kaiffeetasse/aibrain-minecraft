import { connection } from "next/server";

import { guardRead } from "@/lib/guard";
import { ALLROUNDER, loadRoles, rolesDir } from "@/lib/roles";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/** BIZ-2: presets + capability mask for the console (AC3). */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/roles", "roles");
  if (denied) return denied;
  await connection();
  const roles = await loadRoles();
  if (roles.length === 0) {
    return noStore(
      {
        ok: false,
        error: "roles_unavailable",
        detail: `Keine Rollen-Presets in ${rolesDir()} — Mod-Build oder AIBRAIN_ROLES_DIR prüfen.`,
      },
      503,
    );
  }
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
      // the prompt is internal: the console needs the mask, not the wording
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
  });
}
