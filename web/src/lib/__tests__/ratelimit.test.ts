import { describe, expect, it, beforeEach } from "vitest";

import { LIMITS, checkLimit, clientIp, resetLimits } from "../ratelimit";

beforeEach(() => resetLimits());

describe("checkLimit (WEB-5)", () => {
  it("allows exactly max requests inside one window", () => {
    const now = 1_000_000;
    for (let i = 0; i < LIMITS.task.max; i += 1) {
      expect(checkLimit("task", "203.0.113.7", now + i)).toMatchObject({ ok: true });
    }
    const blocked = checkLimit("task", "203.0.113.7", now + LIMITS.task.max);
    expect(blocked.ok).toBe(false);
    if (!blocked.ok) {
      expect(blocked.retryAfter).toBeGreaterThan(0);
      expect(blocked.retryAfter).toBeLessThanOrEqual(60);
      expect(blocked.rejected).toBe(1);
    }
  });

  it("frees the budget after the window slides", () => {
    const now = 2_000_000;
    for (let i = 0; i < LIMITS.task.max; i += 1) checkLimit("task", "ip-a", now);
    expect(checkLimit("task", "ip-a", now + 1).ok).toBe(false);
    expect(checkLimit("task", "ip-a", now + LIMITS.task.windowMs).ok).toBe(true);
  });

  it("keeps classes independent for the same caller", () => {
    const now = 3_000_000;
    for (let i = 0; i < LIMITS.command.max; i += 1) checkLimit("command", "ip-b", now);
    expect(checkLimit("command", "ip-b", now).ok).toBe(false);
    expect(checkLimit("task", "ip-b", now).ok).toBe(true);
    expect(checkLimit("read", "ip-b", now).ok).toBe(true);
  });

  it("keeps callers independent in the same class", () => {
    const now = 4_000_000;
    for (let i = 0; i < LIMITS["sessions-create"].max; i += 1) checkLimit("sessions-create", "ip-c", now);
    expect(checkLimit("sessions-create", "ip-c", now).ok).toBe(false);
    expect(checkLimit("sessions-create", "ip-d", now).ok).toBe(true);
  });

  it("counts repeated blocks so only the first one is audited", () => {
    const now = 5_000_000;
    for (let i = 0; i < LIMITS.auth.max; i += 1) checkLimit("auth", "ip-e", now);
    const first = checkLimit("auth", "ip-e", now);
    const second = checkLimit("auth", "ip-e", now);
    expect(first.ok).toBe(false);
    expect(second.ok).toBe(false);
    if (!first.ok && !second.ok) {
      expect(first.rejected).toBe(1);
      expect(second.rejected).toBe(2);
    }
  });

  it("reads the first forwarded address, else x-real-ip, else local", () => {
    const forwarded = new Request("http://x/", { headers: { "x-forwarded-for": "198.51.100.4, 10.0.0.1" } });
    expect(clientIp(forwarded)).toBe("198.51.100.4");
    const real = new Request("http://x/", { headers: { "x-real-ip": "192.0.2.9" } });
    expect(clientIp(real)).toBe("192.0.2.9");
    expect(clientIp(new Request("http://x/"))).toBe("local");
  });
});
