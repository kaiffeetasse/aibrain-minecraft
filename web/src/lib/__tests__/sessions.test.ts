import { describe, expect, it } from "vitest";

import type { ManagerClient } from "../manager";
import { hostOf, parseCreateSession, sessionView } from "../sessions";

const base = { server: "mc.example.org:25566", username: "Blockmate", consent: true };

describe("parseCreateSession", () => {
  it("accepts a normal form and trims", () => {
    const result = parseCreateSession({ ...base, server: "  mc.example.org:25566 ", username: " Blockmate " });
    expect(result).toEqual({ ok: true, value: { ...base, memory: undefined, label: undefined } });
  });

  it("rejects a short name, missing consent and a malformed host", () => {
    expect(parseCreateSession({ ...base, username: "ab" })).toEqual({ ok: false, error: "invalid_username" });
    expect(parseCreateSession({ server: base.server, username: base.username })).toEqual({ ok: false, error: "consent_required" });
    expect(parseCreateSession({ ...base, server: "has space" })).toEqual({ ok: false, error: "invalid_server" });
    expect(parseCreateSession({ ...base, server: "host:70000" })).toEqual({ ok: false, error: "invalid_server" });
  });

  it("only accepts 1G..4G for the heap", () => {
    expect(parseCreateSession({ ...base, memory: "8G" })).toEqual({ ok: false, error: "invalid_memory" });
    const ok = parseCreateSession({ ...base, memory: "2G" });
    expect(ok.ok && ok.value.memory).toBe("2G");
  });

  it("rejects a non-object body", () => {
    expect(parseCreateSession(null)).toEqual({ ok: false, error: "invalid_body" });
  });
});

describe("hostOf", () => {
  it("strips the port but keeps a bare host", () => {
    expect(hostOf("mc.example.org:25566")).toBe("mc.example.org");
    expect(hostOf("mc.example.org")).toBe("mc.example.org");
  });
});

describe("sessionView", () => {
  const client: ManagerClient = {
    id: "c-1",
    server: "mc.example.org:25566",
    username: "Blockmate",
    port: 18800,
    pid: 4711,
    status: "online",
    error: null,
    errorCode: null,
    createdAt: "2026-12-08T20:00:00Z",
    onlineAt: "2026-12-08T20:00:30Z",
    stoppedAt: null,
    lastSeen: "2026-12-08T20:01:00Z",
    kicks: 0,
    label: null,
    lastState: { inGame: true, pos: [10.2, 64, -3.9], health: 18, food: 17, detail: "arrived" },
  };

  it("passes the observable state and hides the pid", () => {
    const view = sessionView(client);
    expect(view.state).toEqual({ online: true, pos: [10.2, 64, -3.9], health: 18, food: 17, detail: "arrived" });
    expect(JSON.stringify(view)).not.toContain("4711");
    expect(view).not.toHaveProperty("pid");
  });

  it("reports a stopped client as offline even when the last state was in game", () => {
    const view = sessionView({ ...client, status: "stopped" });
    expect(view.state.online).toBe(false);
    expect(view.state.pos).toEqual([10.2, 64, -3.9]);
  });

  it("survives a client without state", () => {
    const view = sessionView({ ...client, status: "starting", lastState: null });
    expect(view.state.pos).toBeNull();
    expect(view.status).toBe("starting");
  });
});
