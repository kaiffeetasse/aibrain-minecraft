/**
 * WEB-3 3b: one poller per web server, many tabs.
 *
 * The browser used to ask `/api/session` every 2 s per tab, and each answer cost
 * two RCON commands (`aibrain agent` + `aibrain status`) — five tabs meant 300
 * commands per minute. The hub polls `aibrain live` once per second no matter
 * how many tabs are open, keeps the position trail for the map and hands every
 * subscriber the same snapshot. No subscriber, no polling.
 *
 * New events (`eventSeq` grows) are fetched once with `aibrain events <since>`
 * and pushed as their own frame, so the console can show what the agent does
 * without a second polling loop.
 */

export type LiveTask = {
  id: string;
  text: string;
  source: string;
  step: number;
  maxSteps: number;
  startedAt?: string;
};

export type LiveBot = {
  pos: [number, number, number];
  dimension: string;
  health?: number;
  food?: number;
  held?: string;
  gamemode?: string;
  inventory?: Record<string, number>;
};

export type LiveSnapshot = {
  v: 1;
  /** Wall clock of the poll that produced this snapshot. */
  ts: number;
  online: boolean;
  error?: string;
  agent: {
    state: string;
    detail: string;
    lastResult: string;
    task: LiveTask | null;
  };
  bot: LiveBot | null;
  queue: unknown[];
  eventSeq: number;
  /** Thinned position trail, oldest first; resets on a dimension change. */
  trail: Array<[number, number, number]>;
};

export type LiveEvent = {
  seq: number;
  ts: number;
  type: string;
  data?: Record<string, unknown>;
};

/** One SSE frame: a full snapshot, or one log event. */
export type LiveFrame =
  | { type: "snapshot"; snapshot: LiveSnapshot }
  | { type: "event"; event: LiveEvent };

export type LiveDeps = {
  /** Runs one `aibrain live` and returns its JSON text. */
  poll: () => Promise<string>;
  /** Runs `aibrain events <since> <limit>`; only called when the seq grew. */
  fetchEvents?: (since: number, limit: number) => Promise<string>;
  intervalMs?: number;
  heartbeatMs?: number;
  maxTrail?: number;
  now?: () => number;
  log?: (line: string) => void;
};

export type LiveHub = {
  subscribe: (send: (frame: LiveFrame) => void) => () => void;
  /** For the metrics line (AC6): ≤ 130 RCON commands per minute. */
  stats: () => { subscribers: number; pollsPerMinute: number; snapshots: number };
  stop: () => void;
};

const OFFLINE = (ts: number, error: string): LiveSnapshot => ({
  v: 1,
  ts,
  online: false,
  error,
  agent: { state: "unknown", detail: "no connection", lastResult: "", task: null },
  bot: null,
  queue: [],
  eventSeq: 0,
  trail: [],
});

export function parseLive(raw: string): Omit<LiveSnapshot, "trail"> {
  const parsed = JSON.parse(raw) as Partial<LiveSnapshot>;
  if (!parsed || typeof parsed !== "object") throw new Error("not an object");
  return {
    v: 1,
    ts: Number(parsed.ts ?? Date.now()),
    online: true,
    agent: {
      state: String(parsed.agent?.state ?? "unknown"),
      detail: String(parsed.agent?.detail ?? ""),
      lastResult: String(parsed.agent?.lastResult ?? ""),
      task: parsed.agent?.task
        ? {
            id: String(parsed.agent.task.id),
            text: String(parsed.agent.task.text ?? ""),
            source: String(parsed.agent.task.source ?? ""),
            step: Number(parsed.agent.task.step ?? 0),
            maxSteps: Number(parsed.agent.task.maxSteps ?? 0),
            startedAt: parsed.agent.task.startedAt,
          }
        : null,
    },
    bot: parsed.bot ?? null,
    queue: Array.isArray(parsed.queue) ? parsed.queue : [],
    eventSeq: Number(parsed.eventSeq ?? 0),
  };
}

/** Adds the new position to the trail unless it moved less than half a block. */
export function appendTrail(
  trail: Array<[number, number, number]>,
  previous: { pos: [number, number, number]; dimension: string } | null,
  bot: LiveBot | null,
  maxTrail: number,
): Array<[number, number, number]> {
  if (!bot) return trail;
  const dimensionChanged = previous !== null && previous.dimension !== bot.dimension;
  const base = dimensionChanged ? [] : trail;
  const last = base[base.length - 1];
  const moved =
    !last ||
    Math.abs(last[0] - bot.pos[0]) >= 0.5 ||
    Math.abs(last[1] - bot.pos[1]) >= 0.5 ||
    Math.abs(last[2] - bot.pos[2]) >= 0.5;
  const next = moved ? [...base, bot.pos] : base;
  return next.length > maxTrail ? next.slice(next.length - maxTrail) : next;
}

export function createLiveHub(deps: LiveDeps): LiveHub {
  const intervalMs = deps.intervalMs ?? 1000;
  const heartbeatMs = deps.heartbeatMs ?? 5000;
  const maxTrail = deps.maxTrail ?? 600;
  const now = deps.now ?? Date.now;
  const log = deps.log ?? (() => {});

  const listeners = new Set<(frame: LiveFrame) => void>();
  const pollTimes: number[] = [];
  let timer: ReturnType<typeof setInterval> | null = null;
  let latest: LiveSnapshot | null = null;
  /** Local clock of the last successful poll, for judging cache freshness. */
  let lastPollAt = 0;
  let previousBot: { pos: [number, number, number]; dimension: string } | null = null;
  let trail: Array<[number, number, number]> = [];
  let inFlight = false;
  let lastSentBody = "";
  let lastSentAt = 0;
  let snapshots = 0;
  let lastSeq = 0;
  /** First snapshot only tells us where "now" is — old events are not new work. */
  let seeded = false;
  let failures = 0;
  /** Timestamp before which the next poll waits (offline backoff). */
  let nextPollAt = 0;

  function snapshot(raw: string): LiveSnapshot {
    const base = parseLive(raw);
    // A restarted server starts its sequence at 0 again: the old trail belongs
    // to a different world state.
    if (base.eventSeq < lastSeq) {
      trail = [];
      previousBot = null;
      lastSeq = 0;
      seeded = false;
    }
    trail = appendTrail(trail, previousBot, base.bot, maxTrail);
    previousBot = base.bot ? { pos: base.bot.pos, dimension: base.bot.dimension } : null;
    return { ...base, trail };
  }

  function fanOut(frame: LiveFrame) {
    for (const send of listeners) {
      try {
        send(frame);
      } catch {
        listeners.delete(send);
      }
    }
  }

  function dispatch(next: LiveSnapshot) {
    const body = JSON.stringify(next);
    const changed = body !== lastSentBody;
    // 5 s heartbeat: even an idle bot proves the stream is alive.
    if (!changed && now() - lastSentAt < heartbeatMs) return;
    lastSentBody = body;
    lastSentAt = now();
    snapshots += 1;
    fanOut({ type: "snapshot", snapshot: next });
  }

  /** Fetches the events the last snapshot announced, oldest first. */
  async function fetchNewEvents(snapshot: LiveSnapshot) {
    const fetchEvents = deps.fetchEvents;
    if (!fetchEvents) return;
    if (!seeded) {
      seeded = true;
      lastSeq = snapshot.eventSeq;
      return;
    }
    if (snapshot.eventSeq <= lastSeq) return;
    try {
      const parsed = JSON.parse(await fetchEvents(lastSeq, 100)) as { events?: LiveEvent[] };
      for (const event of parsed.events ?? []) {
        if (!event || typeof event.seq !== "number") continue;
        lastSeq = Math.max(lastSeq, event.seq);
        fanOut({ type: "event", event });
      }
    } catch {
      /* the next tick retries; the snapshot still goes out */
    }
  }

  async function tick() {
    if (inFlight || now() < nextPollAt) return;
    inFlight = true;
    const at = now();
    pollTimes.push(at);
    while (pollTimes.length && at - pollTimes[0] > 60_000) pollTimes.shift();
    try {
      const raw = await deps.poll();
      failures = 0;
      nextPollAt = 0;
      const next = snapshot(raw);
      latest = next;
      lastPollAt = now();
      dispatch(next);
      await fetchNewEvents(next);
    } catch (error) {
      failures += 1;
      // Be honest after three misses, then back off instead of hammering a
      // dead server: 1 s, 2 s, 5 s — and stay there until a poll succeeds.
      if (failures >= 3) {
        const wait = failures === 3 ? 1000 : failures === 4 ? 2000 : 5000;
        nextPollAt = at + wait;
        const next = OFFLINE(at, error instanceof Error ? error.message : String(error));
        latest = next;
        dispatch(next);
      }
    } finally {
      inFlight = false;
      log(`[live] subscribers=${listeners.size} rcon/min=${pollTimes.length} failures=${failures}`);
    }
  }

  function start() {
    if (timer) return;
    void tick();
    timer = setInterval(() => void tick(), intervalMs);
  }

  function stop() {
    if (timer) clearInterval(timer);
    timer = null;
  }

  return {
    subscribe(send) {
      listeners.add(send);
      // A cached frame answers instantly — but only while it is fresh. After the
      // last tab left, `latest` ages; replaying it would show an old position as
      // live (AC7), so wait for the tick that `start()` fires right away.
      if (latest && now() - lastPollAt < 3 * intervalMs) {
        try {
          send({ type: "snapshot", snapshot: latest });
        } catch {
          listeners.delete(send);
        }
      }
      start();
      return () => {
        listeners.delete(send);
        if (listeners.size === 0) stop();
      };
    },
    stats() {
      return { subscribers: listeners.size, pollsPerMinute: pollTimes.length, snapshots };
    },
    stop,
  };
}
