import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

/**
 * WEB-3 3c: one rule for "which server does this read?" — the chat's session
 * cookie wins, the classic console (no cookie) uses the env target, and with
 * neither there is nothing to read instead of a silent connection to nowhere.
 */
let targetFor: (request: Request) => { target: { host: string; port: number; password: string }; source: string } | null;
let putSession: (id: string, input: { host: string; port: number; password: string; bot: string }) => unknown;
let clearSession: (id?: string) => void;
let sid: string;

beforeAll(async () => {
  vi.stubEnv("AIBRAIN_RCON_HOST", "10.0.0.9");
  vi.stubEnv("AIBRAIN_RCON_PORT", "25590");
  vi.stubEnv("AIBRAIN_RCON_PASSWORD", "env-secret");
  vi.resetModules();
  ({ targetFor } = await import("../live-target"));
  ({ putSession, clearSession } = await import("../session"));
  sid = "11111111-2222-3333-4444-555555555555";
});

afterEach(() => {
  clearSession();
});

describe("targetFor", () => {
  it("uses the session cookie's server", () => {
    putSession(sid, { host: "mc.example.com", port: 25575, password: "session-secret", bot: "AIBrain" });
    const request = new Request("http://localhost/api/history", { headers: { cookie: `bm_sid=${sid}` } });
    expect(targetFor(request)).toEqual({
      target: { host: "mc.example.com", port: 25575, password: "session-secret" },
      source: "session",
    });
  });

  it("falls back to the env server without a cookie (classic console + token)", () => {
    const request = new Request("http://localhost/api/history");
    expect(targetFor(request)).toEqual({
      target: { host: "10.0.0.9", port: 25590, password: "env-secret" },
      source: "env",
    });
  });

  it("ignores an unknown cookie id instead of trusting it", () => {
    const request = new Request("http://localhost/api/history", {
      headers: { cookie: "bm_sid=99999999-2222-3333-4444-555555555555" },
    });
    expect(targetFor(request)?.source).toBe("env");
  });
});
