import { describe, expect, it } from "vitest";

import { decodeVarint, encodeVarint, motdOf, parseStatus, readPacket, statusRequest } from "../ping";

describe("varint", () => {
  it("round-trips small and large values", () => {
    for (const value of [0, 1, 127, 128, 255, 25565, 2 ** 31 - 1]) {
      const encoded = encodeVarint(value);
      expect(decodeVarint(encoded)).toEqual({ value, size: encoded.length });
    }
  });

  it("returns null for an incomplete varint", () => {
    expect(decodeVarint(Buffer.from([0x80]))).toBeNull();
  });
});

describe("statusRequest", () => {
  it("writes a handshake for the status state followed by the status request", () => {
    const packet = statusRequest("mc.example.com", 25565);
    const handshake = readPacket(packet);
    expect(handshake?.id).toBe(0);
    const request = handshake && readPacket(handshake.rest);
    expect(request?.id).toBe(0);
    expect(request?.payload.length).toBe(0);
  });
});

describe("readPacket", () => {
  it("waits for the whole packet and returns the rest", () => {
    const packet = Buffer.concat([encodeVarint(3), encodeVarint(0), Buffer.from("ab")]);
    expect(readPacket(packet.subarray(0, 3))).toBeNull();
    const parsed = readPacket(Buffer.concat([packet, Buffer.from([9])]));
    expect(parsed?.payload.toString()).toBe("ab");
    expect(parsed?.rest.equals(Buffer.from([9]))).toBe(true);
  });
});

describe("parseStatus", () => {
  it("reads version, player counts and a component MOTD", () => {
    const status = parseStatus(
      JSON.stringify({
        version: { name: "26.3", protocol: 776 },
        players: { online: 1, max: 10 },
        description: { text: "Hallo ", extra: [{ text: "Welt" }] },
      }),
    );
    expect(status).toEqual({ online: true, version: "26.3", players: { online: 1, max: 10 }, motd: "Hallo Welt" });
  });

  it("survives a missing MOTD and missing player data", () => {
    expect(parseStatus(JSON.stringify({ version: { name: "26.4" } }))).toEqual({
      online: true,
      version: "26.4",
      players: null,
      motd: null,
    });
    expect(motdOf(undefined)).toBeNull();
  });
});
