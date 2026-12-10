import { rcon } from "./rcon";

export type BotState = {
  online: boolean;
  error?: string;
  agentState: "idle" | "thinking" | "acting" | "busy" | "unknown";
  agentDetail: string;
  lastResult: string;
  bot: {
    name: string;
    pos: [number, number, number];
    health: number;
    food: number;
    dimension: string;
    mode: string;
    task: string;
  } | null;
};

const EMPTY: BotState = {
  online: false,
  agentState: "unknown",
  agentDetail: "no connection",
  lastResult: "",
  bot: null,
};

function parseAgent(line: string) {
  // AGENT idle || detail || last result
  const parts = line.split("||").map((part) => part.trim());
  const state = (parts[0] ?? "").replace(/^AGENT\s*/i, "").trim();
  const detail = parts[1] ?? "";
  const last = parts.slice(2).join(" || ");
  return {
    agentState:
      state === "idle" || state === "busy" || state === "thinking" || state === "acting"
        ? (state as BotState["agentState"])
        : ("unknown" as const),
    agentDetail: detail,
    lastResult: last,
  };
}

function parseStatus(line: string): BotState["bot"] {
  const match = line.match(
    /AIBrain '([^']+)' \| Pos (-?[\d.]+) (-?[\d.]+) (-?[\d.]+) \| HP ([\d.]+) \| Food (\d+) \| Dim (\S+) \| Mode (\S+) \| Task (.*?) \| Last (.*)$/,
  );
  if (!match) return null;
  return {
    name: match[1],
    pos: [Number(match[2]), Number(match[3]), Number(match[4])],
    health: Number(match[5]),
    food: Number(match[6]),
    dimension: match[7] ?? "",
    mode: match[8] ?? "",
    task: match[9] ?? "idle",
  };
}

export async function getBotState(): Promise<BotState> {
  try {
    const agentLine = await rcon("aibrain agent");
    if (!agentLine || !agentLine.startsWith("AGENT")) {
      return { ...EMPTY, error: "unexpected status answer", agentDetail: agentLine.slice(0, 160) };
    }
    const agent = parseAgent(agentLine);
    const statusLine = await rcon("aibrain status");
    return {
      online: true,
      agentState: agent.agentState,
      agentDetail: agent.agentDetail,
      lastResult: agent.lastResult,
      bot: parseStatus(statusLine),
    };
  } catch (error) {
    return {
      ...EMPTY,
      error: error instanceof Error ? error.message : String(error),
    };
  }
}

/**
 * Only the commands the console actually needs. Anything else is rejected
 * before it reaches the server.
 */
const ALLOWED = [
  /^aibrain (spawn|remove|stop|selftest|status|agent)( [A-Za-z0-9_]{1,16})?$/,
  /^aibrain task [^;\n]{1,2000}$/,
  /^aibrain (goto|mine) -?\d{1,7} -?\d{1,7} -?\d{1,7}$/,
  /^aibrain live$/,
  /^aibrain events \d{1,12}( \d{1,3})?$/,
  /^aibrain history( \d{1,2})?$/,
  /^aibrain queue (list|clear)$/,
  /^aibrain queue add [^;\n]{1,2000}$/,
  /^aibrain queue remove [A-Za-z0-9_-]{1,40}$/,
  /^list$/,
  /^data get entity [A-Za-z0-9_]{1,16} Inventory$/,
  /^difficulty (peaceful|easy|normal|hard)$/,
  /^gamerule [a-z_]{1,40} (true|false|\d{1,6})$/,
  /^time set (day|noon|night|midnight|\d{1,6})$/,
];

export function isAllowedCommand(command: string): boolean {
  const trimmed = command.trim();
  return ALLOWED.some((pattern) => pattern.test(trimmed));
}
