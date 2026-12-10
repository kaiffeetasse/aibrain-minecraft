import { HOST_PATTERN } from "./host-pattern";

/**
 * The one-field entry (WEB-8): one address in, everything else derived.
 *
 * Accepts what people actually paste — `mc.example.com`, `host:25566`,
 * `https://mc.example.com/` — and maps the game port to the RCON port that
 * belongs to it on a standard setup (`port - 25565 + 25575`). The RCON port can
 * be overridden in the details drawer for servers with a custom port.
 */

export const DEFAULT_GAME_PORT = 25565;
export const DEFAULT_RCON_PORT = 25575;

export type EntryTarget = {
  /** Normalised `host` or `host:port`, shown back to the user. */
  address: string;
  host: string;
  gamePort: number;
  rconHost: string;
  rconPort: number;
};

export type ParseResult = { ok: true; value: EntryTarget } | { ok: false; error: "invalid_address" | "invalid_port" };

export function parseEntryAddress(input: string, rconPortOverride?: number | null): ParseResult {
  let value = input.trim();
  value = value.replace(/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//, "");
  value = value.replace(/[/?#].*$/, "");
  if (!value) return { ok: false, error: "invalid_address" };

  let host = value;
  let gamePort = DEFAULT_GAME_PORT;
  const colon = value.lastIndexOf(":");
  if (colon > -1 && value.indexOf(":") === colon) {
    host = value.slice(0, colon);
    const raw = value.slice(colon + 1);
    if (!/^\d{1,5}$/.test(raw)) return { ok: false, error: "invalid_port" };
    gamePort = Number(raw);
    if (gamePort < 1 || gamePort > 65535) return { ok: false, error: "invalid_port" };
  }
  if (!HOST_PATTERN.test(host)) return { ok: false, error: "invalid_address" };

  const derived = gamePort - DEFAULT_GAME_PORT + DEFAULT_RCON_PORT;
  const rconPort = rconPortOverride ?? derived;
  if (!Number.isInteger(rconPort) || rconPort < 1 || rconPort > 65535) return { ok: false, error: "invalid_port" };

  return {
    ok: true,
    value: {
      address: gamePort === DEFAULT_GAME_PORT ? host : `${host}:${gamePort}`,
      host,
      gamePort,
      rconHost: host,
      rconPort,
    },
  };
}

export const DEFAULT_BOT = "AIBrain";

/** Task text for `aibrain task` (server rejects quotes/newlines, max 500). */
export function cleanTask(input: string): string {
  return input.replace(/["\r\n]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 500);
}

export type BotStatus = {
  /** Rounded block position, ready for display. */
  pos: string | null;
  /** Current work (`gather_wood[7/20 logs]`), null when the bot is idle. */
  task: string | null;
  /** Last finished task line (`OK 12:00:01 {…}`), null when there is none. */
  last: string | null;
};

/**
 * One `aibrain status` line ->
 * `AIBrain 'AIBrain' | Pos 1.5 2.0 3.0 | HP 20.0 | Food 20 | Dim … | Mode … | Task … | Last …`.
 *
 * WEB-8 live: the entry chat shows what the agent is doing right now instead
 * of three pulsing dots. Parsing lives here (not in the component) so the
 * format is pinned by tests — the mod owns it.
 */
export function parseStatusLine(line: string | null | undefined): BotStatus {
  if (!line) return { pos: null, task: null, last: null };
  const pos = line.match(/\bPos (-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)/);
  const task = line.match(/ \| Task (.*?)(?: \| Last |$)/);
  const last = line.match(/ \| Last (.*)$/);
  const taskText = task?.[1]?.trim() ?? "";
  const lastText = last?.[1]?.trim() ?? "";
  return {
    pos: pos ? `${Math.round(Number(pos[1]))} / ${Math.round(Number(pos[2]))} / ${Math.round(Number(pos[3]))}` : null,
    task: taskText && taskText !== "idle" ? taskText : null,
    last: lastText && lastText !== "no task yet" ? lastText : null,
  };
}

export type AgentLine = {
  busy: boolean;
  /** `thinking (step 2/40)` / `acting: …` while the loop runs, else the last result. */
  state: string;
  /** What the task manager works on (`task idle` → null). */
  task: string | null;
};

/**
 * `AGENT idle || task gather_wood[3/20 logs] || thinking (step 2/40) || OK …`
 * (BotCommands `aibrain agent`). The live line in the chat needs the agent loop
 * state, because a free-text task never shows up in `TaskManager`.
 */
export function parseAgentLine(line: string | null | undefined): AgentLine {
  if (!line) return { busy: false, state: "", task: null };
  const parts = line.split("||").map((part) => part.trim());
  const state = (parts[0] ?? "").replace(/^AGENT\s*/i, "").trim();
  const taskText = (parts[1] ?? "").replace(/^task\s*/i, "").trim();
  return {
    busy: state !== "idle" && state !== "",
    state: parts[2] ?? "",
    task: taskText && taskText !== "idle" ? taskText : null,
  };
}

/** `thinking (step 2/40)` → `denkt nach · Schritt 2/40`; anything else stays. */
export function plainActivity(state: string): string {
  const thinking = state.match(/^thinking \(step (\d+)\/(\d+)\)$/);
  if (thinking) return `denkt nach · Schritt ${thinking[1]}/${thinking[2]}`;
  if (state.startsWith("acting:")) return `arbeitet ·${state.slice("acting:".length)}`;
  return state;
}

/**
 * What the chat's live line shows: `TaskManager` progress for skill runs, the
 * agent loop state for free-text runs, nothing when the bot is idle. Internal
 * placeholders (`task idle`) never reach the user.
 */
export function liveActivity(statusLine: string | null | undefined, agentLine: string | null | undefined): string | null {
  const task = parseStatusLine(statusLine).task;
  if (task) return task;
  const agent = parseAgentLine(agentLine);
  if (!agent.busy) return null;
  const text = plainActivity(agent.state).trim();
  if (!text || /^(?:task\s*)?idle$/i.test(text)) return null;
  return text;
}

export type LiveView = {
  online: boolean;
  /** What the chat's live line shows, or null when the agent is idle. */
  activity: string | null;
  lastResult: string;
  pos: string | null;
  dimension: string | null;
};

type LiveSnapshotLike = {
  online?: boolean;
  agent?: {
    state?: string;
    detail?: string;
    lastResult?: string;
    task?: { step?: number; maxSteps?: number } | null;
  } | null;
  bot?: { pos?: [number, number, number]; dimension?: string } | null;
};

/**
 * WEB-3 3b: the SSE snapshot replaces two text lines. This maps it to what the
 * chat already shows — the same wording as `liveActivity`, so a tab with the
 * stream and a tab on the polling fallback read alike.
 */
export function liveView(snapshot: LiveSnapshotLike | null | undefined): LiveView {
  const agent = snapshot?.agent;
  const bot = snapshot?.bot;
  const statusTask = parseStatusLine(agent?.detail).task;
  const loop =
    agent?.task && (agent.state === "thinking" || agent.state === "acting")
      ? `denkt nach · Schritt ${agent.task.step ?? 0}/${agent.task.maxSteps ?? 0}`
      : null;
  return {
    online: Boolean(snapshot?.online && bot),
    activity: statusTask ?? loop,
    lastResult: agent?.lastResult ?? "",
    pos: bot?.pos ? bot.pos.map((value) => Math.round(value)).join(" / ") : null,
    dimension: bot?.dimension ?? null,
  };
}

/** Codes that mean "your plan is the limit" get a link to `/preise`. */
export function needsUpgrade(code: string | undefined, status: number): boolean {
  return status === 429 || ["quota_exhausted", "role_not_entitled", "role_not_allowed"].includes(code ?? "");
}
