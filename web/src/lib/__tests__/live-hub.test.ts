import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { appendTrail, createLiveHub, parseLive, type LiveFrame } from "../live-hub";

const frame = (pos: [number, number, number], extra: Record<string, unknown> = {}) =>
  JSON.stringify({
    v: 1,
    ts: 1,
    agent: { state: "idle", detail: "idle", lastResult: "", task: null },
    bot: { pos, dimension: "minecraft:overworld", health: 20, food: 20, inventory: {} },
    mode: null,
    queue: [],
    eventSeq: 0,
    ...extra,
  });

describe("parseLive", () => {
  it("falls back to safe values when fields are missing", () => {
    const snapshot = parseLive("{}");
    expect(snapshot.online).toBe(true);
    expect(snapshot.agent.state).toBe("unknown");
    expect(snapshot.bot).toBeNull();
    expect(snapshot.queue).toEqual([]);
  });

  it("throws on invalid JSON so the hub can report offline", () => {
    expect(() => parseLive("not json")).toThrow();
  });
});

describe("appendTrail", () => {
  it("keeps a point only after at least one block of movement", () => {
    let trail: Array<[number, number, number]> = [];
    trail = appendTrail(trail, null, { pos: [0, 64, 0], dimension: "a" }, 10);
    trail = appendTrail(trail, { pos: [0, 64, 0], dimension: "a" }, { pos: [0.4, 64, 0.3], dimension: "a" }, 10);
    expect(trail).toHaveLength(1);
    trail = appendTrail(trail, { pos: [0.4, 64, 0.3], dimension: "a" }, { pos: [1.4, 64, 0.3], dimension: "a" }, 10);
    expect(trail).toEqual([[0, 64, 0], [1.4, 64, 0.3]]);
  });

  it("resets the trail on a dimension change and caps its length", () => {
    let trail: Array<[number, number, number]> = [[1, 2, 3]];
    trail = appendTrail(trail, { pos: [1, 2, 3], dimension: "a" }, { pos: [90, 40, 90], dimension: "b" }, 2);
    expect(trail).toEqual([[90, 40, 90]]);
    trail = appendTrail(trail, { pos: [90, 40, 90], dimension: "b" }, { pos: [95, 40, 90], dimension: "b" }, 2);
    trail = appendTrail(trail, { pos: [95, 40, 90], dimension: "b" }, { pos: [99, 40, 90], dimension: "b" }, 2);
    expect(trail).toHaveLength(2);
    expect(trail[1]).toEqual([99, 40, 90]);
  });

  it("leaves the trail alone while the bot is offline", () => {
    expect(appendTrail([[1, 2, 3]], null, null, 10)).toEqual([[1, 2, 3]]);
  });
});

describe("createLiveHub", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("polls once per tick for many subscribers (AC6)", async () => {
    let calls = 0;
    const hub = createLiveHub({
      poll: async () => {
        calls += 1;
        return frame([0, 64, 0]);
      },
      intervalMs: 1000,
    });
    const seen: string[] = [];
    const offA = hub.subscribe(() => {});
    const offB = hub.subscribe((frame) => {
      if (frame.type === "snapshot") seen.push(JSON.stringify(frame.snapshot.trail));
    });

    await vi.advanceTimersByTimeAsync(3100);
    expect(calls).toBeLessThanOrEqual(4);
    expect(hub.stats().subscribers).toBe(2);
    expect(hub.stats().pollsPerMinute).toBeLessThanOrEqual(60);
    expect(seen.length).toBeGreaterThan(0);
    offA();
    offB();
    expect(hub.stats().subscribers).toBe(0);
  });

  it("does not poll at all without subscribers and stops on the last one", async () => {
    let calls = 0;
    const hub = createLiveHub({ poll: async () => { calls += 1; return frame([0, 64, 0]); }, intervalMs: 1000 });
    await vi.advanceTimersByTimeAsync(3000);
    expect(calls).toBe(0);
    const off = hub.subscribe(() => {});
    await vi.advanceTimersByTimeAsync(10);
    expect(calls).toBe(1); // first frame right away
    await vi.advanceTimersByTimeAsync(1000);
    expect(calls).toBe(2);
    off();
    await vi.advanceTimersByTimeAsync(3000);
    expect(calls).toBe(2);
  });

  it("does not replay a stale cached snapshot to a new subscriber (AC7)", async () => {
    const hub = createLiveHub({ poll: async () => frame([1, 64, 1]), intervalMs: 1000 });
    const first: LiveFrame[] = [];
    const off = hub.subscribe((next) => first.push(next));
    await vi.advanceTimersByTimeAsync(10);
    expect(first).toHaveLength(1);
    off();
    await vi.advanceTimersByTimeAsync(10_000);
    const later: LiveFrame[] = [];
    const offLater = hub.subscribe((next) => later.push(next));
    // Nothing replayed from the past: the first frame comes from a fresh poll.
    expect(later).toHaveLength(0);
    await vi.advanceTimersByTimeAsync(10);
    expect(later).toHaveLength(1);
    offLater();
  });

  it("reports offline in plain words after three failures, then backs off", async () => {
    let calls = 0;
    const hub = createLiveHub({
      poll: async () => {
        calls += 1;
        throw new Error("ECONNREFUSED");
      },
      intervalMs: 1000,
    });
    const last: Array<{ online: boolean; error?: string }> = [];
    const off = hub.subscribe((frame) => {
      if (frame.type === "snapshot") last.push({ online: frame.snapshot.online, error: frame.snapshot.error });
    });
    await vi.advanceTimersByTimeAsync(2100);
    expect(calls).toBe(3);
    expect(last).toHaveLength(1);
    expect(last[0]).toMatchObject({ online: false, error: "ECONNREFUSED" });
    // Fourth poll runs at 3 s, then the backoff stretches to 2 s.
    await vi.advanceTimersByTimeAsync(900);
    expect(calls).toBe(4);
    await vi.advanceTimersByTimeAsync(1900);
    expect(calls).toBe(4);
    await vi.advanceTimersByTimeAsync(200);
    expect(calls).toBe(5);
    off();
  });

  it("streams only events that are new after connecting (no replay of old work)", async () => {
    let seq = 1;
    const hub = createLiveHub({
      poll: async () => frame([0, 64, 0], { eventSeq: seq }),
      fetchEvents: async (since, limit) => {
        const events = [];
        for (let s = since + 1; s <= seq; s += 1) events.push({ seq: s, ts: 1, type: "tool_call", data: { name: "chop" } });
        return JSON.stringify({ events: events.slice(-limit), next: seq });
      },
      intervalMs: 1000,
    });
    const events: Array<{ seq: number; type: string }> = [];
    const snapshots: LiveFrame[] = [];
    const off = hub.subscribe((f) => {
      if (f.type === "event") events.push(f.event);
      else snapshots.push(f);
    });
    await vi.advanceTimersByTimeAsync(10);
    // The first snapshot says "this is where we are"; event 1 happened before
    // the tab opened and must not appear as current activity.
    expect(events).toEqual([]);
    seq = 4;
    await vi.advanceTimersByTimeAsync(1000);
    expect(events.map((e) => e.seq)).toEqual([2, 3, 4]);
    await vi.advanceTimersByTimeAsync(1000);
    expect(events).toHaveLength(3); // nothing new, nothing fetched
    off();
  });

  it("starts the event sequence over after a server restart", async () => {
    let seq = 5;
    const hub = createLiveHub({
      poll: async () => frame([0, 64, 0], { eventSeq: seq }),
      fetchEvents: async (since, limit) => {
        const events = [];
        for (let s = since + 1; s <= seq; s += 1) events.push({ seq: s, ts: 1, type: "t" });
        return JSON.stringify({ events: events.slice(-limit), next: seq });
      },
      intervalMs: 1000,
    });
    const seen: number[] = [];
    const off = hub.subscribe((f) => {
      if (f.type === "event") seen.push(f.event.seq);
    });
    await vi.advanceTimersByTimeAsync(10);
    expect(seen).toEqual([]); // history, not new work
    seq = 0; // restarted server: the sequence starts at 0 again
    await vi.advanceTimersByTimeAsync(1000);
    seq = 3;
    await vi.advanceTimersByTimeAsync(1000);
    expect(seen).toEqual([1, 2, 3]);
    off();
  });

  it("sends an unchanged snapshot only on the heartbeat", async () => {
    const hub = createLiveHub({ poll: async () => frame([0, 64, 0]), intervalMs: 1000, heartbeatMs: 5000 });
    let count = 0;
    const off = hub.subscribe(() => {
      count += 1;
    });
    await vi.advanceTimersByTimeAsync(100);
    expect(count).toBe(1);
    await vi.advanceTimersByTimeAsync(3000);
    expect(count).toBe(1);
    await vi.advanceTimersByTimeAsync(3000);
    expect(count).toBe(2);
    off();
  });

  it("survives a subscriber that throws while others keep getting frames", async () => {
    const hub = createLiveHub({ poll: async () => frame([0, 64, 0]), intervalMs: 1000 });
    let ok = 0;
    hub.subscribe(() => {
      throw new Error("tab closed");
    });
    const off = hub.subscribe(() => {
      ok += 1;
    });
    await vi.advanceTimersByTimeAsync(100);
    await vi.advanceTimersByTimeAsync(2000);
    expect(ok).toBeGreaterThanOrEqual(1);
    expect(hub.stats().subscribers).toBe(1);
    off();
  });
});
