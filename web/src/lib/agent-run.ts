/**
 * Zustand des Client-Agenten (CON-3, ersetzt RCON).
 *
 * Ein Lauf = ein echter Minecraft-Client, den `/api/agent/start` startet. Die
 * Web-Oberfläche braucht drei Dinge: lebt der Prozess noch, was meldet die
 * lokale Client-API (`/state`, `/connection`), und was hat die letzte Aufgabe
 * getan. Alles davon steht hier — bewusst ohne RCON.
 */
import { spawn } from "node:child_process";
import { appendFileSync, mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { join, resolve } from "node:path";

const DATA_DIR = process.env.AIBRAIN_DATA_DIR ?? join(process.cwd(), "data");
const RUN_FILE = join(DATA_DIR, "client-run.json");
export const TASK_LOG = join(DATA_DIR, "client-task.log");

export type TaskRecord = {
  text: string;
  /** `queued` bis der Client im Spiel ist, dann `running`, am Ende `done`/`failed`. */
  status: "queued" | "running" | "done" | "failed";
  pid?: number;
  startedAt?: number;
  finishedAt?: number;
  /** Erste Log-Zeile dieser Aufgabe (damit die Oberfläche nicht alles neu zeigt). */
  firstLine: number;
};

export type ClientRun = {
  pid: number;
  server: string;
  port: number;
  /** `service` = `aibrain-client.service` (Port 18799, von systemd gehalten). */
  mode?: "service" | "spawn";
  account: string;
  startedAt: number;
  task?: TaskRecord | null;
};

export function dataDir(): string {
  return DATA_DIR;
}

/** Repo-Wurzel: in der Produktion zeigt `data/` nach `<repo>/web/data`. */
export function repoRoot(): string {
  const configured = (process.env.AIBRAIN_REPO_DIR ?? "").trim();
  if (configured) return configured;
  return resolve(DATA_DIR, "..", "..");
}

export function readRun(): ClientRun | null {
  try {
    const parsed = JSON.parse(readFileSync(RUN_FILE, "utf8")) as ClientRun;
    return typeof parsed?.pid === "number" ? parsed : null;
  } catch {
    return null;
  }
}

export function writeRun(run: ClientRun): void {
  mkdirSync(DATA_DIR, { recursive: true, mode: 0o700 });
  writeFileSync(RUN_FILE, JSON.stringify(run, null, 2));
}

export function clearRun(): void {
  try {
    writeFileSync(RUN_FILE, "null");
  } catch {
    /* ohne Datei ist auch kein Lauf da */
  }
}

export function pidAlive(pid: number | undefined | null): boolean {
  if (!pid || pid <= 0) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

/** Beendet den Client samt Java-Kind (eigene Prozessgruppe aus `spawn(…, {detached})`). */
export function killGroup(pid: number, signal: NodeJS.Signals = "SIGTERM"): void {
  try {
    process.kill(-pid, signal);
  } catch {
    try {
      process.kill(pid, signal);
    } catch {
      /* schon weg */
    }
  }
}

/** Eine freundliche, kurze Antwort der lokalen Client-API; `null` = nicht erreichbar. */
export async function clientApi(
  port: number,
  path: string,
  timeoutMs = 900,
): Promise<Record<string, unknown> | null> {
  try {
    const response = await fetch(`http://127.0.0.1:${port}${path}`, {
      signal: AbortSignal.timeout(timeoutMs),
      cache: "no-store",
    });
    if (!response.ok) return null;
    return (await response.json()) as Record<string, unknown>;
  } catch {
    return null;
  }
}

export type LogLine = { i: number; at: number; text: string };

/**
 * Zeilen der Aufgaben-Datei ab `from`. Jede Zeile: `<epoch-ms>\t<text>`.
 * Index `i` ist stabil, damit die Oberfläche nur Neues anhängt.
 */
export function readTaskLog(from = 0, max = 400): { lines: LogLine[]; next: number } {
  let raw = "";
  try {
    raw = readFileSync(TASK_LOG, "utf8");
  } catch {
    return { lines: [], next: 0 };
  }
  const all = raw.split("\n").filter((line) => line.length > 0);
  const lines: LogLine[] = [];
  for (let i = from; i < all.length && lines.length < max; i += 1) {
    const tab = all[i].indexOf("\t");
    const at = Number(all[i].slice(0, tab));
    lines.push({
      i,
      at: Number.isFinite(at) ? at : Date.now(),
      text: tab > 0 ? all[i].slice(tab + 1) : all[i],
    });
  }
  return { lines, next: all.length };
}

export function appendTaskLog(lines: string[]): number {
  if (lines.length === 0) return readTaskLog(0, 0).next;
  mkdirSync(DATA_DIR, { recursive: true, mode: 0o700 });
  const at = Date.now();
  appendFileSync(TASK_LOG, lines.map((line) => `${at}\t${line.replace(/\r/g, "")}`).join("\n") + "\n");
  return 0;
}

export function taskLogExists(): boolean {
  return existsSync(TASK_LOG);
}

/**
 * Startet den Aufgaben-Prozess (LLM gegen die Client-API) und schreibt jede
 * Ausgabezeile ins Aufgaben-Log. Wird von /api/agent/task und vom Status-Poll
 * genutzt, damit eine beim Start eingereihte Aufgabe auch wirklich anläuft
 * (2026-12-10: „queued" blieb für immer stehen).
 */
export function startTaskProcess(run: ClientRun, text: string): number | null {
  const firstLine = readTaskLog(0, 0).next;
  const child = spawn(
    "python3",
    ["-u", `${repoRoot()}/scripts/connector_agent.py`, "--task", text, "--max-steps", "12"],
    {
      cwd: repoRoot(),
      env: {
        ...process.env,
        CONNECTOR_API: `http://127.0.0.1:${run.port}`,
        AIBRAIN_DATA_DIR: DATA_DIR,
      },
      stdio: ["ignore", "pipe", "pipe"],
      detached: true,
    },
  );
  let buffer = "";
  const take = (chunk: Buffer) => {
    buffer += chunk.toString("utf8");
    const parts = buffer.split("\n");
    buffer = parts.pop() ?? "";
    const lines = parts.map((line) => line.trimEnd()).filter((line) => line.length > 0);
    if (lines.length > 0) appendTaskLog(lines);
  };
  child.stdout?.on("data", take);
  child.stderr?.on("data", take);
  child.on("exit", (code) => {
    const current = readRun();
    if (!current?.task || current.task.pid !== child.pid) return;
    writeRun({
      ...current,
      task: {
        ...current.task,
        status: code === 0 ? "done" : "failed",
        finishedAt: Date.now(),
      },
    });
  });
  child.unref();

  writeRun({
    ...run,
    task: { text, status: "running", pid: child.pid, startedAt: Date.now(), firstLine },
  });
  return child.pid ?? null;
}
