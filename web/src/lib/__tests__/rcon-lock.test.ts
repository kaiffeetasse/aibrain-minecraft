import { beforeEach, describe, expect, it } from "vitest";

import { RconBusy, clearQueues, queueDepth, rconQueue } from "../rcon-lock";

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

describe("rconQueue", () => {
  beforeEach(() => clearQueues());

  it("runs tasks for one server strictly one after the other", async () => {
    const order: string[] = [];
    let running = 0;
    let peak = 0;
    const task = (name: string, delay: number) => async () => {
      running += 1;
      peak = Math.max(peak, running);
      order.push(`${name}:start`);
      await sleep(delay);
      order.push(`${name}:end`);
      running -= 1;
      return name;
    };

    await Promise.all([
      rconQueue("mc", task("a", 20)),
      rconQueue("mc", task("b", 1)),
      rconQueue("mc", task("c", 1)),
    ]);

    // Not "a,b,c in any order": exactly one socket at a time, FIFO afterwards.
    expect(order).toEqual(["a:start", "a:end", "b:start", "b:end", "c:start", "c:end"]);
    expect(peak).toBe(1);
  });

  it("keeps different servers independent", async () => {
    let running = 0;
    let peak = 0;
    const task = async () => {
      running += 1;
      peak = Math.max(peak, running);
      await sleep(15);
      running -= 1;
    };
    await Promise.all([rconQueue("a", task), rconQueue("b", task)]);
    expect(peak).toBe(2);
  });

  it("fails fast with RconBusy instead of opening a socket when the line is full", async () => {
    const release = new Promise<void>((resolve) => {
      const running = rconQueue("full", async () => {
        await new Promise((done) => setTimeout(done, 50));
      });
      void running;
      setTimeout(resolve, 5);
    });
    await release;
    expect(queueDepth("full")).toBe(1);
    await expect(rconQueue("full", async () => "never", { maxWaiting: 1 })).rejects.toBeInstanceOf(RconBusy);
  });

  it("gives up after waitMs while the previous command hangs", async () => {
    let started = 0;
    const hanging = rconQueue("slow", async () => {
      started += 1;
      await sleep(200);
    });
    await expect(rconQueue("slow", async () => "second", { waitMs: 20 })).rejects.toBeInstanceOf(RconBusy);
    await hanging;
    expect(queueDepth("slow")).toBe(0);
    // The queue is usable afterwards.
    expect(await rconQueue("slow", async () => "next")).toBe("next");
    expect(started).toBe(1);
  });
});
