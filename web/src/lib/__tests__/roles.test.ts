import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { ALLROUNDER, loadRoles, parseRole, roleAllowsSkill, roleById } from "../roles";

let dir: string;

beforeEach(() => {
  dir = mkdtempSync(path.join(tmpdir(), "aibrain-roles-"));
  process.env.AIBRAIN_ROLES_DIR = dir;
});

afterEach(() => {
  delete process.env.AIBRAIN_ROLES_DIR;
  rmSync(dir, { recursive: true, force: true });
});

function preset(id: string, extra: Record<string, unknown> = {}) {
  return JSON.stringify({
    id,
    displayName: id,
    icon: "x",
    priceTier: "specialist",
    prompt: "p",
    tools: ["gather_wood", "finish"],
    skills: ["gather_wood"],
    capabilities: { can: ["Holz"], cannot: ["Bauen"] },
    limits: { maxSteps: 12 },
    ...extra,
  });
}

describe("specialist role presets (BIZ-2)", () => {
  it("reads the presets from disk and keeps the capability mask", async () => {
    writeFileSync(path.join(dir, "lumberjack.json"), preset("lumberjack"));
    const roles = await loadRoles();
    expect(roles).toHaveLength(1);
    expect(roles[0].displayName).toBe("lumberjack");
    expect(roles[0].capabilities.can).toEqual(["Holz"]);
    expect(roles[0].capabilities.cannot).toEqual(["Bauen"]);
  });

  it("an unreadable preset does not take the console down", async () => {
    writeFileSync(path.join(dir, "broken.json"), "{not json");
    writeFileSync(path.join(dir, "miner.json"), preset("miner"));
    const roles = await loadRoles();
    expect(roles.map((role) => role.id)).toEqual(["miner"]);
  });

  it("rejects an empty tool list instead of granting everything", () => {
    expect(() => parseRole(JSON.stringify({ id: "x", tools: [] }), "x")).toThrow(/tools\[\] is empty/);
  });

  it("skill mask: place_block is out of scope for a lumberjack", async () => {
    mkdirSync(dir, { recursive: true });
    writeFileSync(path.join(dir, "lumberjack.json"), preset("lumberjack"));
    const role = await roleById("lumberjack");
    expect(role).not.toBeNull();
    expect(roleAllowsSkill(role, "gather_wood")).toBe(true);
    expect(roleAllowsSkill(role, "place_block")).toBe(false);
    // no role = all-rounder, nothing is masked
    expect(roleAllowsSkill(null, "place_block")).toBe(true);
    expect(await roleById(ALLROUNDER)).toBeNull();
    expect(await roleById("../etc/passwd")).toBeNull();
  });
});
