/**
 * BIZ-2: specialist roles. The JSON files in `config/aibrain/roles/` are the
 * single source — the mod bundles the same files as classpath fallbacks, this
 * module reads them from disk. A role is a *smaller* tool set, not a runtime
 * veto: the mod does not even register the other tools.
 */
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

export type RolePreset = {
  id: string;
  displayName: string;
  icon: string;
  priceTier: string;
  prompt: string;
  tools: string[];
  skills: string[];
  capabilities: { can: string[]; cannot: string[] };
  limits: { maxSteps: number };
};

export const ALLROUNDER = "allrounder";

/** Default lookup: `web/../config/aibrain/roles` (repo layout), overridable for Docker. */
export function rolesDir(): string {
  return process.env.AIBRAIN_ROLES_DIR ?? path.resolve(process.cwd(), "..", "config", "aibrain", "roles");
}

export function parseRole(raw: string, fallbackId: string): RolePreset {
  const json = JSON.parse(raw) as Partial<RolePreset> & { capabilities?: { can?: string[]; cannot?: string[] } };
  if (!Array.isArray(json.tools) || json.tools.length === 0) {
    throw new Error(`role ${fallbackId}: tools[] is empty`);
  }
  return {
    id: json.id ?? fallbackId,
    displayName: json.displayName ?? fallbackId,
    icon: json.icon ?? "",
    priceTier: json.priceTier ?? "specialist",
    prompt: json.prompt ?? "",
    tools: json.tools,
    skills: json.skills ?? [],
    capabilities: { can: json.capabilities?.can ?? [], cannot: json.capabilities?.cannot ?? [] },
    limits: { maxSteps: json.limits?.maxSteps ?? 0 },
  };
}

/** All specialist presets on disk, sorted by id. Missing dir → empty list. */
export async function loadRoles(): Promise<RolePreset[]> {
  const dir = rolesDir();
  let files: string[];
  try {
    files = (await readdir(/* turbopackIgnore: true */ dir)).filter((name) => name.endsWith(".json"));
  } catch {
    return [];
  }
  const roles: RolePreset[] = [];
  for (const file of files.sort()) {
    try {
      roles.push(parseRole(await readFile(/* turbopackIgnore: true */ path.join(/* turbopackIgnore: true */ dir, file), "utf8"), file.replace(/\.json$/, "")));
    } catch {
      /* an unreadable preset must not take the console down */
    }
  }
  return roles;
}

export async function roleById(id: string): Promise<RolePreset | null> {
  if (!/^[a-z0-9_-]{2,32}$/.test(id) || id === ALLROUNDER) return null;
  const roles = await loadRoles();
  return roles.find((role) => role.id === id) ?? null;
}

/** The capability mask the console shows for a skill button. */
export function roleAllowsSkill(role: RolePreset | null, skill: string): boolean {
  if (!role) return true;
  return role.skills.includes(skill) || role.tools.includes(skill);
}
