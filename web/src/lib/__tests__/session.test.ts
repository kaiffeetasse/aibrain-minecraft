import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { clearSession, getSession, publicSession, putSession } from "../session";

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
    putSession({ host: "mc", port: 25576, password: "rcon-pw", bot: "AIBrain" });
    expect(getSession()?.password).toBe("rcon-pw");
    const visible = publicSession(getSession());
    expect(JSON.stringify(visible)).not.toContain("rcon-pw");
    expect(visible).toMatchObject({ host: "mc", port: 25576, bot: "AIBrain" });
  });

  it("expires after two hours without a request", () => {
    putSession({ host: "mc", port: 25576, password: "rcon-pw", bot: "AIBrain" });
    vi.advanceTimersByTime(2 * 60 * 60 * 1000 + 1);
    expect(getSession()).toBeNull();
  });

  it("refreshes the TTL on use", () => {
    putSession({ host: "mc", port: 25576, password: "rcon-pw", bot: "AIBrain" });
    vi.advanceTimersByTime(60 * 60 * 1000);
    expect(getSession()).not.toBeNull();
    vi.advanceTimersByTime(60 * 60 * 1000);
    expect(getSession()).not.toBeNull();
  });
});
