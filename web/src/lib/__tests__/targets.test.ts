import { afterEach, describe, expect, it } from "vitest";

import { HOST_PATTERN, TargetError, isPrivateAddress, validateTarget } from "../targets";

describe("host pattern", () => {
  it("accepts normal hostnames and rejects markup", () => {
    for (const good of ["mc", "play.example.org", "127.0.0.1", "a-b.c"]) {
      expect(HOST_PATTERN.test(good)).toBe(true);
    }
    for (const bad of ["", "-mc", "mc-", "mc example.org", "http://mc", "mc/../x"]) {
      expect(HOST_PATTERN.test(bad)).toBe(false);
    }
  });
});

describe("private address detection", () => {
  it("classifies v4 ranges", () => {
    for (const address of ["127.0.0.1", "10.1.2.3", "172.20.0.5", "192.168.1.1", "169.254.1.1", "100.64.0.1", "0.0.0.0"]) {
      expect(isPrivateAddress(address)).toBe(true);
    }
    for (const address of ["8.8.8.8", "1.1.1.1", "203.0.113.7"]) {
      expect(isPrivateAddress(address)).toBe(false);
    }
  });

  it("classifies v6 ranges and mapped v4", () => {
    for (const address of ["::1", "fd00::1", "fe80::1", "::ffff:127.0.0.1"]) {
      expect(isPrivateAddress(address)).toBe(true);
    }
    expect(isPrivateAddress("2606:4700:4700::1111")).toBe(false);
  });
});

describe("validateTarget", () => {
  const saved = process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS;
  afterEach(() => {
    if (saved === undefined) delete process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS;
    else process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS = saved;
  });

  it("blocks loopback and private literals", async () => {
    delete process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS;
    await expect(validateTarget("127.0.0.1")).rejects.toMatchObject({ code: "target_not_allowed" });
    await expect(validateTarget("10.0.0.5")).rejects.toMatchObject({ code: "target_not_allowed" });
  });

  it("blocks a hostname that resolves into a private net", async () => {
    delete process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS;
    await expect(validateTarget("mc", async () => [{ address: "172.18.0.7" }])).rejects.toBeInstanceOf(TargetError);
  });

  it("allows public names", async () => {
    delete process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS;
    await expect(validateTarget("play.example.org", async () => [{ address: "203.0.113.7" }])).resolves.toBeUndefined();
  });

  it("honours AIBRAIN_ALLOW_PRIVATE_TARGETS=1 for the dev server", async () => {
    process.env.AIBRAIN_ALLOW_PRIVATE_TARGETS = "1";
    await expect(validateTarget("127.0.0.1")).resolves.toBeUndefined();
    await expect(validateTarget("mc", async () => [{ address: "172.18.0.7" }])).resolves.toBeUndefined();
  });

  it("reports malformed names and dns failures", async () => {
    await expect(validateTarget("http://mc")).rejects.toMatchObject({ code: "invalid_target" });
    await expect(
      validateTarget("nope.invalid", async () => {
        const error = new Error("not found") as NodeJS.ErrnoException;
        error.code = "ENOTFOUND";
        throw error;
      }),
    ).rejects.toMatchObject({ code: "dns_failed" });
  });
});
