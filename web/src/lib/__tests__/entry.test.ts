import { describe, expect, it } from "vitest";

import { cleanTask, parseEntryAddress } from "../entry";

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
