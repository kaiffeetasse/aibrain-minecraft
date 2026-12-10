/**
 * UX-7: exactly one RCON connection per server at a time.
 *
 * Vanilla RCON hands command output to the wrong client when two connections
 * are open at once: in a measured burst of ten parallel `list` calls, four
 * answers came back duplicated ("…AIBrain" twice in one packet), and other
 * connections got no answer at all and sat until their timeout — which the
 * console then reported as a 502. The game server has one command queue, so the
 * console must not open a second socket while the first is still waiting.
 *
 * This queue serialises every RCON call per target (host:port + password hash).
 * It is bounded: once `maxWaiting` callers are in line, the next one fails fast
 * with `RconBusy` instead of piling up sockets and timeouts; the web route turns
 * that into a plain-language "server is busy, try again" answer.
 */

export class RconBusy extends Error {
  readonly key: string;

  constructor(key: string) {
    super("RCON is busy with another command");
    this.name = "RconBusy";
    this.key = key;
  }
}

type Queue = { tail: Promise<void>; waiting: number };

const queues = new Map<string, Queue>();

export type QueueOptions = {
  /** Callers allowed in line behind the running command. */
  maxWaiting?: number;
  /** Longest a caller waits before it gets `RconBusy`. */
  waitMs?: number;
};

/** Number of callers waiting behind the running command (for tests/metrics). */
export function queueDepth(key: string): number {
  return queues.get(key)?.waiting ?? 0;
}

export function clearQueues(): void {
  queues.clear();
}

/** Runs `task` after every earlier task for `key` has finished. */
export async function rconQueue<T>(key: string, task: () => Promise<T>, options: QueueOptions = {}): Promise<T> {
  const maxWaiting = options.maxWaiting ?? 12;
  const waitMs = options.waitMs ?? 15_000;

  let queue = queues.get(key);
  if (!queue) {
    queue = { tail: Promise.resolve(), waiting: 0 };
    queues.set(key, queue);
  }
  if (queue.waiting >= maxWaiting) throw new RconBusy(key);

  queue.waiting += 1;
  const previous = queue.tail;
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  queue.tail = previous.then(() => gate);

  const current = queue;
  try {
    if (current.waiting > 1) {
      let timer: ReturnType<typeof setTimeout> | null = null;
      const timeout = new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new RconBusy(key)), waitMs);
        timer.unref?.();
      });
      try {
        await Promise.race([previous, timeout]);
      } finally {
        if (timer) clearTimeout(timer);
      }
    }
    return await task();
  } finally {
    current.waiting -= 1;
    release();
    if (current.waiting === 0 && queues.get(key) === current) queues.delete(key);
  }
}
