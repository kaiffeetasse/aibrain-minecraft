import { connection } from "next/server";

import { identityProbe } from "@/lib/auth";
import { throttle } from "@/lib/guard";
import { ALLROUNDER, loadRoles, rolesDir } from "@/lib/roles";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * BIZ-2: presets + capability mask for the console (AC3).
 *
 * WEB-8: the presets are product configuration, not a secret — the console
 * shows them in the drawer before anyone signs in, and a first visit must not
 * land a 401 in the console just for asking. Starting a task with a role still
 * needs the operator token and the entitlement gate.
 */
export async function GET(request: Request) {
  const limited = throttle(request, "read", { route: "/api/roles", action: "roles.read" });
  if (limited) return limited;
  const me = identityProbe(request);
  await connection();
  const roles = await loadRoles();
  if (roles.length === 0) {
    console.warn(`[roles] keine Presets in ${rolesDir()}`);
    return noStore(
      {
        ok: false,
        error: "roles_unavailable",
        // K5 (Tester 2026-12-10): Klartext statt Dateipfad; der Pfad steht im Log.
        detail: "Die Rollen-Presets fehlen auf diesem Server. Der Betreiber muss die Installation prüfen.",
      },
      503,
    );
  }
  return noStore({
    ok: true,
    signedIn: me.signedIn,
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
