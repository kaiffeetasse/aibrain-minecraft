import { describe, expect, it } from "vitest";

import { clearQueues } from "../rcon-lock";
import { rconBatch, rconWith } from "../rcon";

/**
 * Opt-in against a real Minecraft server (never in the default run):
 *   RCON_LIVE_HOST=127.0.0.1 RCON_LIVE_PORT=25577 RCON_LIVE_PASSWORD=... \
 *   pnpm exec vitest run src/lib/__tests__/rcon-live.test.ts
 *
 * It pins the UX-7 finding: without the per-server queue, ten parallel `list`
 * calls made vanilla RCON duplicate its answer into the same packet and leave
 * other connections unanswered until the timeout.
 */
const host = process.env.RCON_LIVE_HOST ?? "";
const port = Number(process.env.RCON_LIVE_PORT ?? 0);
const password = process.env.RCON_LIVE_PASSWORD ?? "";
const ready = host.length > 0 && port > 0 && password.length > 0;
const target = { host, port, password };

describe.skipIf(!ready)("live RCON (opt-in)", () => {
  it("answers a batch on one connection", async () => {
    clearQueues();
    const answers = await rconBatch(target, ["list", "aibrain status", "aibrain role", "aibrain live"], 8000);
    expect(answers[0]).toMatch(/players online/i);
    expect(answers[3].length).toBeGreaterThan(0);
  }, 20_000);

  it("ten parallel commands never get a duplicated or empty answer", async () => {
    clearQueues();
    const answers = await Promise.all(Array.from({ length: 10 }, () => rconWith(target, "list", 8000)));
    for (const answer of answers) {
      expect(answer).toMatch(/^There are \d+ of a max of \d+ players online/);
      // The measured failure mode: the answer appears twice inside one packet.
      expect(answer.split("players online:").length - 1).toBe(1);
    }
  }, 60_000);
});
