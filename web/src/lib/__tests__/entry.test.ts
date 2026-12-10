import { describe, expect, it } from "vitest";

import { cleanTask, clockTime, liveActivity, liveView, needsUpgrade, parseAgentLine, parseEntryAddress, parseStatusLine, plainActivity, shouldResumeRun } from "../entry";

describe("parseEntryAddress (WEB-8)", () => {
  it("derives the RCON port from a bare host", () => {
    const result = parseEntryAddress("mc.example.com");
    expect(result).toEqual({
      ok: true,
      value: {
        address: "mc.example.com",
        host: "mc.example.com",
        gamePort: 25565,
        rconHost: "mc.example.com",
        rconPort: 25575,
      },
    });
  });

  it("keeps a game port and shifts the RCON port with it", () => {
    const result = parseEntryAddress("play.example.org:25566");
    expect(result.ok && result.value.rconPort).toBe(25576);
    expect(result.ok && result.value.address).toBe("play.example.org:25566");
  });

  it("accepts pasted URLs and whitespace", () => {
    expect(parseEntryAddress("  https://mc.example.com/some/path  ")).toMatchObject({
      ok: true,
      value: { host: "mc.example.com", gamePort: 25565 },
    });
  });

  it("allows an explicit RCON port override", () => {
    expect(parseEntryAddress("127.0.0.1", 25574)).toMatchObject({ ok: true, value: { rconPort: 25574 } });
  });

  it("rejects hosts with a scheme-only or empty body", () => {
    expect(parseEntryAddress("https://")).toEqual({ ok: false, error: "invalid_address" });
    expect(parseEntryAddress("   ")).toEqual({ ok: false, error: "invalid_address" });
  });

  it("rejects bad ports and bad host characters", () => {
    expect(parseEntryAddress("mc.example.com:0")).toEqual({ ok: false, error: "invalid_port" });
    expect(parseEntryAddress("mc.example.com:70000")).toEqual({ ok: false, error: "invalid_port" });
    expect(parseEntryAddress("mc.example.com:abc")).toEqual({ ok: false, error: "invalid_port" });
    expect(parseEntryAddress("mc example.com")).toEqual({ ok: false, error: "invalid_address" });
  });
});

describe("cleanTask", () => {
  it("flattens newlines and quotes and caps the length", () => {
    expect(cleanTask('  fäll 10 "Bäume"\nund bring sie hin  ')).toBe("fäll 10 Bäume und bring sie hin");
    expect(cleanTask("x".repeat(700)).length).toBe(500);
  });
});

describe("parseStatusLine (WEB-8 live)", () => {
  const line =
    "AIBrain 'AIBrain' | Pos 344.6 101.0 600.3 | HP 20.0 | Food 20 | Dim minecraft:overworld | Mode survival | Task gather_wood[7/20 logs, tree 21 99 -3] | Last OK 04:29:51 {\"gained\":20}";

  it("reads position, the running task and the last result", () => {
    expect(parseStatusLine(line)).toEqual({
      pos: "345 / 101 / 600",
      task: "gather_wood[7/20 logs, tree 21 99 -3]",
      last: 'OK 04:29:51 {"gained":20}',
    });
  });

  it("treats an idle bot as having no task", () => {
    const idle = "AIBrain 'AIBrain' | Pos 0.0 64.0 0.0 | HP 20.0 | Food 20 | Dim minecraft:overworld | Mode survival | Task idle | Last no task yet";
    expect(parseStatusLine(idle)).toEqual({ pos: "0 / 64 / 0", task: null, last: null });
  });

  it("keeps the task when the mod has not finished anything yet", () => {
    const running =
      "AIBrain 'AIBrain' | Pos 1.0 2.0 3.0 | HP 20.0 | Food 20 | Dim minecraft:overworld | Mode survival | Task thinking (step 2/40) | Last no task yet";
    expect(parseStatusLine(running).task).toBe("thinking (step 2/40)");
    expect(parseStatusLine(running).last).toBeNull();
  });

  it("returns nulls for an empty answer (bot not spawned)", () => {
    expect(parseStatusLine(undefined)).toEqual({ pos: null, task: null, last: null });
    expect(parseStatusLine("Kein AIBrain aktiv.")).toEqual({ pos: null, task: null, last: null });
  });
});

describe("parseAgentLine (WEB-8 live)", () => {
  it("reads the agent loop state and the task manager line", () => {
    const line = "AGENT busy || task gather_wood[7/20 logs] || thinking (step 2/40) || OK 04:29:51 {\"gained\":20}";
    expect(parseAgentLine(line)).toEqual({
      busy: true,
      state: "thinking (step 2/40)",
      task: "gather_wood[7/20 logs]",
    });
  });

  it("is idle without a running task", () => {
    expect(parseAgentLine("AGENT idle || task idle || FAIL agent: no API key || FAIL agent: no API key")).toEqual({
      busy: false,
      state: "FAIL agent: no API key",
      task: null,
    });
  });

  it("has no state for an empty answer", () => {
    expect(parseAgentLine(undefined)).toEqual({ busy: false, state: "", task: null });
  });
});

describe("plainActivity", () => {
  it("translates the agent loop states", () => {
    expect(plainActivity("thinking (step 3/40)")).toBe("denkt nach · Schritt 3/40");
    expect(plainActivity("acting: gather_wood[2/20 logs]")).toBe("arbeitet · gather_wood[2/20 logs]");
    expect(plainActivity("FAIL agent: no API key")).toBe("FAIL agent: no API key");
  });
});

describe("liveActivity (WEB-8 chat line)", () => {
  const status = (task: string) =>
    `AIBrain 'AIBrain' | Pos 1.0 2.0 3.0 | HP 20.0 | Food 20 | Dim minecraft:overworld | Mode survival | Task ${task} | Last no task yet`;

  it("prefers the skill progress from the task manager", () => {
    expect(liveActivity(status("gather_wood[7/20 logs]"), "AGENT busy || task gather_wood[7/20 logs] || acting: gather_wood[7/20 logs] || –")).toBe(
      "gather_wood[7/20 logs]",
    );
  });

  it("falls back to the agent loop for free-text tasks", () => {
    expect(liveActivity(status("idle"), "AGENT busy || task idle || thinking (step 2/200) || agent running: \"…\"")).toBe(
      "denkt nach · Schritt 2/200",
    );
  });

  it("shows nothing while the bot is idle", () => {
    expect(liveActivity(status("idle"), "AGENT idle || task idle || FAIL agent: no API key || FAIL agent: no API key")).toBeNull();
    expect(liveActivity(status("idle"), undefined)).toBeNull();
  });

  it("never shows the internal placeholder", () => {
    expect(liveActivity(status("idle"), "AGENT busy || task idle || task idle || task idle")).toBeNull();
  });
});

describe("needsUpgrade", () => {
  it("links to the plans for quota and role refusals", () => {
    expect(needsUpgrade("quota_exhausted", 429)).toBe(true);
    expect(needsUpgrade("role_not_entitled", 403)).toBe(true);
    expect(needsUpgrade("role_not_allowed", 403)).toBe(true);
    expect(needsUpgrade("anything", 429)).toBe(true);
  });

  it("stays quiet for ordinary errors", () => {
    expect(needsUpgrade("unreachable", 502)).toBe(false);
    expect(needsUpgrade("invalid_server", 400)).toBe(false);
    expect(needsUpgrade(undefined, 200)).toBe(false);
  });
});

describe("liveView (WEB-3 3b)", () => {
  it("prefers the skill progress from the status text", () => {
    const view = liveView({
      online: true,
      agent: {
        state: "acting",
        detail: "AIBrain 'AIBrain' | Pos 600.5 101.0 600.5 | HP 20 | Food 20 | Dim minecraft:overworld | Mode idle | Task gather_wood[7/20 logs] | Last OK agent: found tree",
        lastResult: "OK agent: found tree",
        task: { step: 3, maxSteps: 200 },
      },
      bot: { pos: [600.5, 101, 600.5], dimension: "minecraft:overworld" },
    });
    expect(view.activity).toBe("gather_wood[7/20 logs]");
    expect(view.online).toBe(true);
    expect(view.pos).toBe("601 / 101 / 601");
    expect(view.dimension).toBe("minecraft:overworld");
  });

  it("falls back to the LLM loop step for free-text runs", () => {
    const view = liveView({
      online: true,
      agent: { state: "thinking", detail: "task idle", lastResult: "", task: { step: 3, maxSteps: 200 } },
      bot: { pos: [0, 64, 0], dimension: "minecraft:overworld" },
    });
    expect(view.activity).toBe("denkt nach · Schritt 3/200");
  });

  it("shows nothing when the agent is idle or the stream reports offline", () => {
    expect(liveView({ online: true, agent: { state: "idle", detail: "idle" }, bot: { pos: [0, 64, 0] } }).activity).toBeNull();
    const offline = liveView({ online: false, agent: { state: "unknown", detail: "no connection" }, bot: null });
    expect(offline.online).toBe(false);
    expect(offline.pos).toBeNull();
  });
});

describe("shouldResumeRun (WEB-8: fremde, beendete Läufe nicht als Chat zeigen)", () => {
  it("nimmt einen laufenden Auftrag an, auch ohne Tab-Kennung", () => {
    expect(shouldResumeRun({ running: true, startedAt: 1, task: { status: "running", active: true } }, null)).toBe(true);
    expect(shouldResumeRun({ running: true, startedAt: 1, task: { status: "queued" } }, null)).toBe(true);
  });

  it("lässt einen beendeten Lauf fremder Tabs beim Einstieg", () => {
    expect(shouldResumeRun({ running: true, startedAt: 1, task: { status: "done", active: false } }, null)).toBe(false);
    expect(shouldResumeRun({ running: true, startedAt: 1, task: { status: "done" } }, "2")).toBe(false);
  });

  it("findet den eigenen Lauf nach einem Reload wieder", () => {
    expect(shouldResumeRun({ running: true, startedAt: 42, task: { status: "done" } }, "42")).toBe(true);
  });

  it("nimmt keinen Lauf an, wenn der Client nicht läuft", () => {
    expect(shouldResumeRun({ running: false }, "42")).toBe(false);
    expect(shouldResumeRun(null, "42")).toBe(false);
  });
});

describe("clockTime", () => {
  it("formatiert echte Zeitstempel als HH:MM", () => {
    expect(clockTime(new Date(2026, 11, 10, 19, 30).getTime())).toBe("19:30");
  });
});
