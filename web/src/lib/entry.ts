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

/** Was `/api/agent/status` über einen laufenden Client sagt (nur die Felder, die hier zählen). */
export type ResumeStatus = {
  running?: boolean;
  startedAt?: number;
  task?: { status?: string; active?: boolean } | null;
} | null;

/** Kennung eines Laufs im Tab, damit ein Reload den Chat wiederfindet. */
export const RUN_STORAGE_KEY = "bm_run_started";

/**
 * WEB-8: Beim Laden übernimmt die Seite einen Lauf nur, wenn er gerade arbeitet
 * (queued/läuft) oder aus diesem Tab stammt. Ein beendeter Lauf eines früheren
 * Besuchers darf nicht als eigener Chat erscheinen — sonst zeigt die Startseite
 * fremde Aufgaben mit frischen Zeitstempeln statt des Einstiegs.
 */
export function shouldResumeRun(status: ResumeStatus, ownRunStartedAt: string | null): boolean {
  if (!status?.running) return false;
  const task = status.task;
  if (task && (task.status === "queued" || task.active === true)) return true;
  if (!ownRunStartedAt) return false;
  return String(status.startedAt ?? "") === ownRunStartedAt;
}

/** Unix-ms → „19:30" (deutsche Uhrzeit wie im Chat); ohne Wert die aktuelle Zeit. */
export function clockTime(at: number | null | undefined): string {
  const value = typeof at === "number" && Number.isFinite(at) ? at : Date.now();
  return new Date(value).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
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

/* ---------------------------------------------------------------- Client-Agent */

export type ClientPhase = "connecting" | "play" | "disconnected";

/** `/connection` der Client-API → drei Zustände, die die Oberfläche braucht. */
export function clientPhase(connection: { phase?: unknown } | null | undefined): ClientPhase {
  const phase = String(connection?.phase ?? "").toUpperCase();
  if (phase === "PLAY") return "play";
  if (phase === "DISCONNECTED") return "disconnected";
  return "connecting";
}

/**
 * Warum der Client nicht auf den Server kam — in einem Satz, den ein Mensch
 * versteht. Der rohe Disconnect-Text steht weiter im Drawer.
 */
export function plainDisconnect(reason: string | null | undefined): string {
  const text = (reason ?? "").trim();
  const lowered = text.toLowerCase();
  if (!text) return "Der Client ist noch nicht auf dem Server.";
  if (lowered.includes("white-list") || lowered.includes("whitelist") || lowered.includes("not white")) {
    return "Dieser Server lässt nur bestimmte Spieler rein (Whitelist). Frag den Betreiber nach einer Freigabe.";
  }
  if (lowered.includes("banned") || lowered.includes("gebannt")) return "Dieser Server hat den Account gesperrt.";
  if (lowered.includes("outdated") || lowered.includes("incompatible")) {
    return "Server und Client sprechen nicht dieselbe Minecraft-Version.";
  }
  if (lowered.includes("full")) return "Der Server ist voll.";
  if (lowered.includes("authentication") || lowered.includes("verify username")) {
    return "Der Server akzeptiert die Microsoft-Anmeldung nicht.";
  }
  if (lowered.includes("closed") || lowered.includes("reset") || lowered.includes("timed out")) {
    return "Die Verbindung wurde unterbrochen — versuche es noch einmal.";
  }
  return `Der Client kam nicht auf den Server: ${text.slice(0, 160)}`;
}

/**
 * Minecraft-IDs (`minecraft:oak_log`) gehören der Maschine, nicht dem Menschen.
 * C3/C5 (Tester 2026-12-10): das Abschluss-Ergebnis im Chat war englisch bzw.
 * roh — hier wird es ein deutscher Satz, ohne JSON und ohne Namensraum.
 */
const ITEMS: Record<string, string> = {
  air: "Luft",
  dirt: "Erde",
  grass_block: "Grasblock",
  sand: "Sand",
  gravel: "Kies",
  clay: "Ton",
  stone: "Stein",
  cobblestone: "Bruchstein",
  deepslate: "Tiefenschiefer",
  oak_log: "Eichenstamm",
  birch_log: "Birkenstamm",
  spruce_log: "Fichtenstamm",
  jungle_log: "Tropenbaumstamm",
  acacia_log: "Akazienstamm",
  dark_oak_log: "Schwarzeichenstamm",
  oak_planks: "Eichenholzbretter",
  oak_sapling: "Eichensetzling",
  spruce_sapling: "Fichtensetzling",
  stick: "Stock",
  crafting_table: "Werkbank",
  chest: "Truhe",
  furnace: "Ofen",
  torch: "Fackel",
  coal: "Kohle",
  coal_ore: "Kohleerz",
  iron_ore: "Eisenerz",
  iron_ingot: "Eisenbarren",
  raw_iron: "Roheisen",
  wheat: "Weizen",
  wheat_seeds: "Weizensamen",
  wooden_pickaxe: "Holzspitzhacke",
  stone_pickaxe: "Steinspitzhacke",
  wooden_axe: "Holzaxt",
  water: "Wasser",
  lava: "Lava",
  zombie: "Zombie",
  spider: "Spinne",
  cow: "Kuh",
  sheep: "Schaf",
};

/** `minecraft:sand` → `Sand`; unbekannte IDs werden lesbar, nie mit Namensraum. */
export function itemName(id: string): string {
  const key = id.replace(/^minecraft:/, "");
  return ITEMS[key] ?? key.replace(/_/g, " ");
}

/** Ersetzt alle `minecraft:<id>`-Vorkommen mitten im Satz. */
export function plainItems(text: string): string {
  return text.replace(/\bminecraft:([a-z0-9_]+)/g, (_match, id: string) => itemName(id));
}

/**
 * Der Abschluss einer Aufgabe in einem Satz (C3). Reihenfolge zählt: erst die
 * Sonderfälle, die der Mod wirklich schreibt, dann der Klartext-Fallback.
 */
/** Roh-JSON im Text (C5): die Fehlermeldung zählt, nicht die Klammern. */
function unjson(raw: string): string {
  const text = (raw ?? "").trim();
  if (!text.includes("{")) return text;
  const field = text.match(/"(?:error|detail|message)"\s*:\s*"([^"]{2,160})"/);
  const before = text.replace(/\s*\{[\s\S]*$/, "").trim();
  if (field) return before ? `${before}: ${field[1]}` : field[1];
  return text.replace(/\{[^{}]*\}/g, "").replace(/\s+/g, " ").trim();
}

export function plainResult(ok: boolean, raw: string): string {
  const text = plainItems(unjson(raw));
  const rejected = text.match(/^Der Server hat den Client abgelehnt:\s*(.+)$/i);
  if (rejected) return plainDisconnect(rejected[1]);
  if (/^(?:no verification requested|keine pr(?:u|ü)fung angefordert)$/i.test(text)) {
    return ok ? "der Agent hat seine Aufgabe beendet." : "der Agent hat ohne Prüfung abgebrochen.";
  }
  const timeout = text.match(/^timeout mining\s+(\S+)/i);
  if (timeout) return `${itemName(timeout[1])} ließ sich nicht abbauen (Zeit abgelaufen).`;
  const block = text.match(/^block at\s+(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s+is\s+(\S+)$/i);
  if (block) {
    const [, x, y, z, what] = block;
    return `${what === "Luft" ? "dort ist jetzt Luft" : `dort ist ${what}`} (${x}, ${y}, ${z}).`;
  }
  const gathered = text.match(/^(\d+)\s*\/\s*(\d+)\s+(.+?)\s+gesammelt(?:\s*\((?:vorher )?(\d+)\))?$/i);
  if (gathered) {
    const [, have, want, item] = gathered;
    return `${have} von ${want} ${item} gesammelt.`;
  }
  return text ? `${text.replace(/[.\s]+$/, "")}.` : ok ? "erledigt." : "ohne Ergebnis beendet.";
}

export type AgentLogLine = { kind: "tool" | "final" | "result" | "stop" | "note"; text: string };

function coordsFrom(raw: string): string | null {
  try {
    const data = JSON.parse(raw) as { x?: unknown; y?: unknown; z?: unknown };
    const numbers = [data.x, data.y, data.z].map((value) => Number(value));
    return numbers.every((value) => Number.isFinite(value)) ? numbers.map((value) => Math.round(value)).join(", ") : null;
  } catch {
    return null;
  }
}

/**
 * Eine Zeile aus `scripts/connector_agent.py` → eine Chatzeile auf Deutsch.
 * Unbekannte Zeilen werden übersetzt statt roh gezeigt; `null` heißt „nicht zeigen".
 */
export function agentLogLine(line: string): AgentLogLine | null {
  const text = line.trim();
  if (!text) return null;
  const tool = text.match(/^\[tool\]\s+(\w+)\s*(\{.*\})?\s*->\s*(.*)$/);
  if (tool) {
    const [, name, rawArgs] = tool;
    const at = rawArgs ? coordsFrom(rawArgs) : null;
    let said: string | null = null;
    if (rawArgs) {
      try {
        said = (JSON.parse(rawArgs) as { text?: string }).text ?? null;
      } catch {
        said = null;
      }
    }
    switch (name) {
      case "goto":
        return { kind: "tool", text: at ? `Gehe zu ${at}.` : "Gehe zum Ziel." };
      case "mine":
        return { kind: "tool", text: at ? `Baue den Block bei ${at} ab.` : "Baue einen Block ab." };
      case "place":
        return { kind: "tool", text: at ? `Setze einen Block bei ${at}.` : "Setze einen Block." };
      case "chat":
        return { kind: "tool", text: said ? `Sage: „${said}“` : "Schreibe in den Chat." };
      case "state":
        return { kind: "tool", text: "Sehe mich um." };
      case "block":
        return { kind: "tool", text: at ? `Prüfe den Block bei ${at}.` : "Prüfe einen Block." };
      default:
        return { kind: "tool", text: `${name}${at ? ` bei ${at}` : ""}.` };
    }
  }
  const final = text.match(/^\[agent\]\s+final:\s*(.+)$/i);
  if (final) return { kind: "final", text: plainItems(final[1]) };
  // UX-4: die nächste Aufgabe aus der Warteschlange beginnt (Web-Prozess).
  const queued = text.match(/^\[queue\]\s*startet:\s*(.+)$/i);
  if (queued) return { kind: "note", text: `Jetzt dran: ${queued[1]}` };
  const stop = text.match(/^\[stop\]\s*(.*)$/i);
  if (stop) return { kind: "stop", text: "Angehalten." };
  // Fortschritt vor dem Spielbeitritt („warte auf den Server …", „verbunden als …")
  const note = text.match(/^\[agent\]\s+(.+)$/i);
  if (note) {
    const rejected = note[1].match(/^Server hat den Client abgelehnt:\s*(.+)$/i);
    return { kind: "note", text: rejected ? plainDisconnect(rejected[1]) : plainItems(note[1]) };
  }
  const result = text.match(/^(PASS|FAIL):\s*(.+)$/i);
  if (result) {
    if (/no api key/i.test(result[2])) {
      return { kind: "result", text: "Die Sprachsteuerung ist nicht eingerichtet (API-Schlüssel fehlt)." };
    }
    const ok = result[1].toUpperCase() === "PASS";
    return { kind: "result", text: `${ok ? "Geschafft" : "Nicht geschafft"} · ${plainResult(ok, result[2])}` };
  }
  return null;
}

/** `detail` der Client-API (`goto 12 70 -4`, `walk to …`, `stopped`) als Tätigkeit. */
export function activityText(detail: string | null | undefined): string | null {
  const text = (detail ?? "").trim();
  if (!text || /^no player/i.test(text)) return null;
  if (/^stopped$/i.test(text)) return null;
  const goto = text.match(/^goto\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)/i);
  if (goto) return `geht zu ${goto[1]}, ${goto[2]}, ${goto[3]}`;
  const walk = text.match(/^walk(?: to)?\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)/i);
  if (walk) return `läuft zu ${walk[1]}, ${walk[2]}, ${walk[3]}`;
  const mine = text.match(/^mine\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)/i);
  if (mine) return `baut den Block bei ${mine[1]}, ${mine[2]}, ${mine[3]} ab`;
  const place = text.match(/^place(?: at)?\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)/i);
  if (place) return `setzt einen Block bei ${place[1]}, ${place[2]}, ${place[3]}`;
  if (/^arrived/i.test(text)) return "ist angekommen";
  if (/^stuck/i.test(text)) return "kommt nicht weiter";
  return text.slice(0, 80);
}
