import { describe, expect, it } from "vitest";

import { createSnapshotStore } from "../snapshot-cache";

describe("createSnapshotStore", () => {
  it("collapses concurrent callers onto one load", async () => {
    const store = createSnapshotStore<string>();
    let loads = 0;
    const load = async () => {
      loads += 1;
      await new Promise((resolve) => setTimeout(resolve, 10));
      return "state";
    };
    const [a, b, c] = await Promise.all([store.get("k", load), store.get("k", load), store.get("k", load)]);
    expect([a, b, c]).toEqual(["state", "state", "state"]);
    expect(loads).toBe(1);
    expect(store.stats().hits).toBe(2);
  });

  it("serves the cached value inside the ttl and reloads after it", async () => {
    let clock = 1000;
    const store = createSnapshotStore<string>({ ttlMs: 500, now: () => clock });
    let loads = 0;
    const load = async () => `v${++loads}`;
    expect(await store.get("k", load)).toBe("v1");
    clock += 499;
    expect(await store.get("k", load)).toBe("v1");
    clock += 2;
    expect(await store.get("k", load)).toBe("v2");
  });

  it("never caches an error — the next caller retries", async () => {
    const store = createSnapshotStore<string>();
    let loads = 0;
    const failing = async () => {
      loads += 1;
      throw new Error("rcon down");
    };
    await expect(store.get("k", failing)).rejects.toThrow("rcon down");
    expect(await store.get("k", async () => "ok")).toBe("ok");
    expect(loads).toBe(1);
  });

  it("keeps servers apart", async () => {
    const store = createSnapshotStore<string>({ ttlMs: 10_000 });
    expect(await store.get("a", async () => "A")).toBe("A");
    expect(await store.get("b", async () => "B")).toBe("B");
    expect(store.stats().size).toBe(2);
  });
});
