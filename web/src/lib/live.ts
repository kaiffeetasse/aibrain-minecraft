import { createHash } from "node:crypto";

import { createLiveHub, type LiveHub } from "./live-hub";
import { rconWith, type RconTarget } from "./rcon";

/**
 * WEB-3 3b: one poller per target server, shared by every open tab.
 *
 * A snapshot is per-target (`aibrain live` on the session's RCON), so the hub is
 * cached by host/port/password. `globalThis` keeps it across a dev reload; the
 * store is bounded and stops the oldest poller when it overflows.
 */
const holder = globalThis as unknown as { __aibrainLiveHubs?: Map<string, LiveHub> };
const MAX_HUBS = 8;

function keyOf(target: RconTarget): string {
  const secret = createHash("sha256").update(target.password).digest("hex").slice(0, 12);
  return `${target.host}:${target.port}:${secret}`;
}

export function liveHubFor(target: RconTarget): LiveHub {
  const store = (holder.__aibrainLiveHubs ??= new Map<string, LiveHub>());
  const key = keyOf(target);
  const existing = store.get(key);
  if (existing) return existing;

  const hub = createLiveHub({
    poll: () => rconWith(target, "aibrain live", 4000),
    fetchEvents: (since, limit) => rconWith(target, `aibrain events ${since} ${limit}`, 4000),
    log: (line) => console.log(`${line} ${target.host}:${target.port}`),
  });
  store.set(key, hub);
  while (store.size > MAX_HUBS) {
    const oldest = store.keys().next().value as string;
    store.get(oldest)?.stop();
    store.delete(oldest);
  }
  return hub;
}
