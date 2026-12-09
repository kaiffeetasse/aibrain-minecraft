import { afterEach, describe, expect, it } from "vitest";

import { redact, shortIp } from "../audit";

const touched: string[] = [];

afterEach(() => {
  for (const name of touched.splice(0)) delete process.env[name];
});

describe("shortIp (WEB-5 AC: gekürzte IP)", () => {
  it("shortens IPv4 to /24", () => {
    expect(shortIp("203.0.113.77")).toBe("203.0.113.0/24");
  });

  it("shortens IPv6 to /48", () => {
    expect(shortIp("2001:db8:1234:5678::1")).toBe("2001:db8:1234::/48");
  });

  it("falls back to local for garbage", () => {
    expect(shortIp("")).toBe("local");
    expect(shortIp("not-an-ip")).toBe("local");
    expect(shortIp("1.2.3")).toBe("local");
  });
});

describe("redact (WEB-5 AC7: keine Geheimnisse im Log)", () => {
  it("masks the configured web token wherever it appears", () => {
    process.env.AIBRAIN_WEB_TOKEN = "super-secret-token-value";
    touched.push("AIBRAIN_WEB_TOKEN");
    expect(redact('aibrain task "use super-secret-token-value"')).toBe('aibrain task "use ***"');
  });

  it("masks the RCON password", () => {
    process.env.AIBRAIN_RCON_PASSWORD = "rcon-pw-123456";
    touched.push("AIBRAIN_RCON_PASSWORD");
    expect(redact("connect rcon-pw-123456 now")).toBe("connect *** now");
  });

  it("masks long hex blobs even without an env match", () => {
    expect(redact("token aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")).toBe("token ***");
  });

  it("keeps ordinary tasks readable and cuts at 200 chars", () => {
    expect(redact("fäll 10 Bäume am Spawn")).toBe("fäll 10 Bäume am Spawn");
    expect(redact("x".repeat(300)).length).toBe(201);
  });
});
