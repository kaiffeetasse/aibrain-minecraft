/**
 * UX-7: one snapshot per second per server, no matter how many callers.
 *
 * Under load several tabs asked for the state at the same moment; every answer
 * opened its own RCON sockets, and the game server answered some of them twice
 * and others not at all (→ 502). This store collapses concurrent callers onto
 * one in-flight load and serves the result for `ttlMs`, so a burst costs one
 * round of commands instead of one per request. Errors are never cached — the
 * next caller retries for real.
 */

export type SnapshotStore<T> = {
  get: (key: string, load: () => Promise<T>) => Promise<T>;
  clear: () => void;
  stats: () => { size: number; hits: number; misses: number };
};

export function createSnapshotStore<T>(
  options: { ttlMs?: number; now?: () => number } = {},
): SnapshotStore<T> {
  const ttlMs = options.ttlMs ?? 900;
  const now = options.now ?? Date.now;
  const values = new Map<string, { value: T; at: number }>();
  const inFlight = new Map<string, Promise<T>>();
  let hits = 0;
  let misses = 0;

  return {
    get(key, load) {
      const cached = values.get(key);
      if (cached && now() - cached.at < ttlMs) {
        hits += 1;
        return Promise.resolve(cached.value);
      }
      const running = inFlight.get(key);
      if (running) {
        hits += 1;
        return running;
      }
      misses += 1;
      const promise = load()
        .then((value) => {
          values.set(key, { value, at: now() });
          // Bounded: a long-lived process talking to many hosts must not grow.
          while (values.size > 32) {
            const oldest = values.keys().next().value as string;
            values.delete(oldest);
          }
          return value;
        })
        .finally(() => {
          inFlight.delete(key);
        });
      inFlight.set(key, promise);
      return promise;
    },
    clear() {
      values.clear();
      inFlight.clear();
      hits = 0;
      misses = 0;
    },
    stats() {
      return { size: values.size, hits, misses };
    },
  };
}
