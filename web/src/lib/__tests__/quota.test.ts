import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { auditFile, getAccount, updateAccount, usageFile } from "../accounts";
import { hostAllowed, quotaState, roleGate, startTask, completeTask, refundStart } from "../quota";
import { TIERS } from "../tiers";

let dir: string;
const ENV = { ...process.env };

beforeEach(() => {
  dir = mkdtempSync(path.join(tmpdir(), "aibrain-quota-"));
  process.env.AIBRAIN_DATA_DIR = path.join(dir, "data");
  process.env.AIBRAIN_USAGE_FILE = path.join(dir, "state", "usage.jsonl");
  process.env.AIBRAIN_FREE_HOSTS = "127.0.0.1, play.example.org";
  delete process.env.AIBRAIN_FREE_MAX_RUNTIME_MS;
  // Ein aus der Shell exportiertes AIBRAIN_QUOTA_DISABLED (z. B. nach `. .secrets/aibrain-web.env`)
  // machte diese Fälle still grün-los: der 21. Start ging durch. Die Tests prüfen die harte Grenze.
  delete process.env.AIBRAIN_QUOTA_DISABLED;
});

afterEach(() => {
  process.env = { ...ENV };
  rmSync(dir, { recursive: true, force: true });
});

function start(n = 1, now = new Date("2026-12-08T12:00:00Z")) {
  return startTask("local", { source: "skill", task: `gather_wood {"count":${n}}` }, now);
}

describe("free tier quota (BIZ-1)", () => {
  it("allows exactly 20 tasks per month and rejects the 21st", () => {
    for (let i = 0; i < 20; i += 1) expect(start(i).ok).toBe(true);
    const rejected = start(21);
    expect(rejected.ok).toBe(false);
    if (rejected.ok) throw new Error("unreachable");
    expect(rejected.code).toBe("quota_exhausted");
    expect(rejected.detail).toContain("20/20");
    expect(rejected.detail).toContain("Paket");
    expect(getAccount().used).toBe(20);
    expect(quotaState(getAccount()).exhausted).toBe(true);
  });

  it("lets exactly one of two parallel starts through with one task left", async () => {
    updateAccount("local", { used: 19 });
    const results = await Promise.all([
      Promise.resolve().then(() => start(1)),
      Promise.resolve().then(() => start(2)),
    ]);
    expect(results.filter((result) => result.ok)).toHaveLength(1);
    expect(results.filter((result) => !result.ok)).toHaveLength(1);
    expect(getAccount().used).toBe(20);
  });

  it("resets the monthly counter at the month boundary but keeps pack credits", () => {
    for (let i = 0; i < 20; i += 1) start(i);
    expect(getAccount("local", new Date("2026-12-31T23:59:00Z")).used).toBe(20);

    const january = new Date("2027-01-01T00:00:01Z");
    const afterReset = startTask("local", { source: "skill", task: "gather_wood" }, january);
    expect(afterReset.ok).toBe(true);
    expect(getAccount("local", january)).toMatchObject({ period: "2027-01", used: 1 });

    updateAccount("local", { tier: "pack50", credits: 5 });
    startTask("local", { source: "task", task: "chop 10 logs" }, january);
    startTask("local", { source: "task", task: "chop 10 logs" }, january);
    expect(getAccount("local", january).credits).toBe(3);
    const march = new Date("2027-03-05T00:00:00Z");
    expect(getAccount("local", march).credits).toBe(3);
    expect(getAccount("local", march).used).toBe(0);
  });

  it("does not charge a rejected start and refunds a start that never ran", () => {
    const first = start();
    expect(first.ok).toBe(true);
    if (!first.ok) throw new Error("unreachable");
    expect(getAccount().used).toBe(1);
    refundStart("local", first.usage, "rcon failed");
    expect(getAccount().used).toBe(0);

    updateAccount("local", { tier: "pack50", credits: 1 });
    const credit = startTask("local", { source: "task", task: "chop" });
    expect(credit.ok).toBe(true);
    if (!credit.ok) throw new Error("unreachable");
    expect(getAccount().credits).toBe(0);
    refundStart("local", credit.usage);
    expect(getAccount().credits).toBe(1);
  });

  it("keeps free accounts on their whitelist only", () => {
    const account = getAccount();
    expect(hostAllowed(account, "127.0.0.1")).toBe(true);
    expect(hostAllowed(account, "PLAY.EXAMPLE.ORG")).toBe(true);
    expect(hostAllowed(account, "someone-else.example.net")).toBe(false);

    updateAccount("local", { whitelist: ["mc.local"] });
    expect(hostAllowed(getAccount(), "someone-else.example.net")).toBe(false);
    updateAccount("local", { tier: "allrounder" });
    expect(hostAllowed(getAccount(), "someone-else.example.net")).toBe(true);
  });

  it("binds a specialist to one role instead of a monthly counter", () => {
    updateAccount("local", { tier: "specialist" });
    const missing = startTask("local", { source: "task", task: "chop" });
    expect(missing.ok).toBe(false);
    if (missing.ok) throw new Error("unreachable");
    expect(missing.code).toBe("role_not_allowed");

    updateAccount("local", { role: "lumberjack", used: 500 });
    const bound = startTask("local", { source: "task", task: "chop" });
    expect(bound.ok).toBe(true);
    expect(TIERS.specialist.tasksPerMonth).toBeNull();
  });

  it("lets a specialist run only the role it owns (BIZ-1 × BIZ-2)", () => {
    updateAccount("local", { tier: "specialist", role: "lumberjack" });
    const foreign = startTask("local", { source: "task", task: "bewache die Basis", role: "guard" });
    expect(foreign.ok).toBe(false);
    if (foreign.ok) throw new Error("unreachable");
    expect(foreign.code).toBe("role_not_entitled");
    // a refused start costs nothing and does not touch the role
    expect(getAccount().used).toBe(0);
    expect(getAccount().role).toBe("lumberjack");

    const names: Record<string, string> = { lumberjack: "Holzfäller", guard: "Wächter" };
    const gate = roleGate(getAccount(), "guard", new Date(), (id) => names[id] ?? id);
    expect(gate.ok).toBe(false);
    if (gate.ok) throw new Error("unreachable");
    expect(gate.detail).toContain("Holzfäller");
    expect(gate.detail).toContain("Wächter");

    const own = startTask("local", { source: "task", task: "fäll 5 Bäume", role: "lumberjack" });
    expect(own.ok).toBe(true);
    if (!own.ok) throw new Error("unreachable");
    expect(own.usage.role).toBe("lumberjack");
  });

  it("runs the owned role when a specialist just connects, and lets other tiers pick any preset", () => {
    updateAccount("local", { tier: "specialist", role: "farmer" });
    const substituted = roleGate(getAccount(), null);
    expect(substituted.ok).toBe(true);
    if (!substituted.ok) throw new Error("unreachable");
    expect(substituted.role).toBe("farmer");
    expect(substituted.substituted).toBe(true);

    updateAccount("local", { tier: "free", role: null });
    const trial = startTask("local", { source: "task", task: "fäll 5 Bäume", role: "lumberjack" });
    expect(trial.ok).toBe(true);
    if (!trial.ok) throw new Error("unreachable");
    // the ledger books the role that actually ran, not the account default
    expect(trial.usage.role).toBe("lumberjack");
  });

  it("expires unused credits after twelve months", () => {
    updateAccount("local", { tier: "pack50", credits: 10, creditsExpireAt: "2027-12-08T00:00:00Z" });
    expect(getAccount("local", new Date("2027-12-08T00:00:01Z")).credits).toBe(0);
    const expired = startTask("local", { source: "task", task: "chop" }, new Date("2027-12-09T00:00:00Z"));
    expect(expired.ok).toBe(false);
  });

  it("writes one usage start line per task and an audit line for admin changes", () => {
    const one = start(1);
    expect(one.ok).toBe(true);
    if (!one.ok) throw new Error("unreachable");
    completeTask(one.usage, "ok", 1200);
    start(2);

    const lines = readFileSync(usageFile(), "utf8")
      .trim()
      .split("\n")
      .map((line) => JSON.parse(line) as { phase: string; account: string; quotaAfter: { used: number } });
    expect(lines.filter((line) => line.phase === "start")).toHaveLength(2);
    expect(lines.filter((line) => line.phase === "finish")).toHaveLength(1);
    expect(lines[0]).toMatchObject({ account: "local", phase: "start" });
    expect(lines[0].quotaAfter.used).toBe(1);
    expect(getAccount().used).toBe(2);

    updateAccount("local", { credits: 42 }, "support");
    const audit = JSON.parse(readFileSync(auditFile(), "utf8").trim()) as { actor: string; before: unknown; after: { credits: number } };
    expect(audit.actor).toBe("support");
    expect(audit.after.credits).toBe(42);
    expect(audit.before).toBeDefined();
  });
});
