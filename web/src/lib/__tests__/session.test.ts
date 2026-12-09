import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MAX_SESSIONS, clearSession, getSession, publicSession, putSession, sessionCount, setSessionRole } from "../session";

const A = "11111111-1111-4111-8111-111111111111";
const B = "22222222-2222-4222-8222-222222222222";

describe("session store", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    clearSession();
  });

  afterEach(() => {
    clearSession();
    vi.useRealTimers();
  });

  it("keeps the password in memory but never exposes it", () => {
    putSession(A, { host: "mc", port: 25576, password: "rcon-pw", bot: "AIBrain" });
    expect(getSession(A)?.password).toBe("rcon-pw");
    const visible = publicSession(getSession(A));
    expect(JSON.stringify(visible)).not.toContain("rcon-pw");
    expect(visible).toMatchObject({ host: "mc", port: 25576, bot: "AIBrain" });
  });

  it("expires after two hours without a request", () => {
    putSession(A, { host: "mc", port: 25576, password: "rcon-pw", bot: "AIBrain" });
    vi.advanceTimersByTime(2 * 60 * 60 * 1000 + 1);
    expect(getSession(A)).toBeNull();
    expect(sessionCount()).toBe(0);
  });

  it("refreshes the TTL on use", () => {
    putSession(A, { host: "mc", port: 25576, password: "rcon-pw", bot: "AIBrain" });
    vi.advanceTimersByTime(60 * 60 * 1000);
    expect(getSession(A)).not.toBeNull();
    vi.advanceTimersByTime(60 * 60 * 1000);
    expect(getSession(A)).not.toBeNull();
  });

  it("keeps two browsers apart — one id never reaches the other session", () => {
    putSession(A, { host: "a.example.com", port: 25575, password: "pw-a", bot: "Alice" });
    putSession(B, { host: "b.example.com", port: 25575, password: "pw-b", bot: "Bob" });
    expect(getSession(A)?.password).toBe("pw-a");
    expect(getSession(B)?.password).toBe("pw-b");
    expect(getSession("33333333-3333-4333-8333-333333333333")).toBeNull();

    clearSession(A);
    expect(getSession(A)).toBeNull();
    // Clearing one session must not log the other user out.
    expect(getSession(B)?.password).toBe("pw-b");
  });

  it("scopes the role to its own session", () => {
    putSession(A, { host: "mc", port: 25576, password: "pw", bot: "AIBrain", role: "lumberjack" });
    putSession(B, { host: "mc", port: 25576, password: "pw", bot: "AIBrain" });
    setSessionRole(A, "miner");
    expect(getSession(A)?.role).toBe("miner");
    expect(getSession(B)?.role).toBeNull();
  });

  it("refuses new sessions above the cap instead of growing without bound", () => {
    for (let i = 0; i < MAX_SESSIONS; i += 1) {
      const id = `${String(i).padStart(8, "0")}-0000-4000-8000-000000000000`;
      expect(putSession(id, { host: "mc", port: 25576, password: "pw", bot: "AIBrain" })).not.toBeNull();
    }
    expect(putSession("99999999-9999-4999-8999-999999999999", { host: "mc", port: 25576, password: "pw", bot: "AIBrain" }))
      .toBeNull();
    // An existing browser may still reconnect after the cap is reached.
    const first = "00000000-0000-4000-8000-000000000000";
    expect(putSession(first, { host: "mc", port: 25576, password: "pw2", bot: "AIBrain" })).not.toBeNull();
    expect(getSession(first)?.password).toBe("pw2");
  });
});
