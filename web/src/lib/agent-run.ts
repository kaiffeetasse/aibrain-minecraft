/**
 * Zustand des Client-Agenten (CON-3, ersetzt RCON).
 *
 * Ein Lauf = ein echter Minecraft-Client, den `/api/agent/start` startet. Die
 * Web-Oberfläche braucht drei Dinge: lebt der Prozess noch, was meldet die
 * lokale Client-API (`/state`, `/connection`), und was hat die letzte Aufgabe
 * getan. Alles davon steht hier — bewusst ohne RCON.
 */
import { execFileSync, spawn } from "node:child_process";
import { appendFileSync, mkdirSync, readFileSync, renameSync, writeFileSync, existsSync } from "node:fs";
import { join, resolve } from "node:path";

import { enqueue, type QueuedTask, shift } from "./task-queue";

const DATA_DIR = process.env.AIBRAIN_DATA_DIR ?? join(process.cwd(), "data");
const RUN_FILE = join(DATA_DIR, "client-run.json");
const PLAN_FILE = join(DATA_DIR, "task-plan.json");
export const TASK_LOG = join(DATA_DIR, "client-task.log");

export type PlanTodo = { text: string; status: "pending" | "in_progress" | "done" };

/**
 * Live-Plan einer Aufgabe (Titel, Checkliste, „was gerade getan wird“), den der
 * Agent (`scripts/connector_agent.py`) in `task-plan.json` schreibt. Gehört nur
 * zur Aufgabe mit derselben pid — sonst ist es der Rest eines alten Laufs.
 */
export type TaskPlan = {
  pid: number;
  title: string | null;
  todos: PlanTodo[];
  current: string;
  updatedAt?: number;
};

export type TaskRecord = {
  text: string;
  /** `queued` bis der Client im Spiel ist, dann `running`, am Ende `done`/`failed`. */
  status: "queued" | "running" | "done" | "failed" | "cancelled";
  pid?: number;
  startedAt?: number;
  finishedAt?: number;
  /** Grund fuer Ende/Abbruch, sichtbar in der Oberflaeche (z.B. "Vom Bediener gestoppt"). */
  detail?: string;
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
  /**
   * UX-4: Aufgaben, die während eines Laufs hereinkommen. Der Web-Prozess
   * startet sie der Reihe nach, sobald der Client frei ist (`pumpQueue`) —
   * auch bei geschlossenem Browser-Tab.
   */
  queue?: QueuedTask[];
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

const CLIENT_UNIT = "aibrain-client.service";

/** MainPID des systemd-Client-Dienstes (0/fehler, wenn der Dienst nicht läuft). */
function serviceMainPid(): number | null {
  try {
    const out = execFileSync("systemctl", ["show", "-p", "MainPID", "--value", CLIENT_UNIT], {
      encoding: "utf8",
      timeout: 1500,
    }).trim();
    const pid = Number(out);
    return Number.isFinite(pid) && pid > 0 ? pid : null;
  } catch {
    return null;
  }
}

/**
 * Lauf-Info mit lebendigem Prozess: Nach einem Neustart von
 * `aibrain-client.service` (systemd) steht in `client-run.json` noch die alte,
 * tote PID — Aufgaben über die Weboberfläche scheiterten dann mit
 * „Der Client läuft nicht mehr". Ist der Dienst aktiv, wird die Datei einmal
 * mit der echten MainPID aufgefrischt; tote Aufgaben-Reste fliegen dabei raus.
 */
export function resolveRun(): ClientRun | null {
  const run = readRun();
  if (run && pidAlive(run.pid)) return run;
  const mainPid = serviceMainPid();
  if (!mainPid) return run;
  const taskAlive = Boolean(run?.task && pidAlive(run.task.pid));
  const healed: ClientRun = {
    pid: mainPid,
    server: run?.server ?? "mc.kai.gg",
    port: run?.port ?? 18799,
    mode: "service",
    account: run?.account ?? "SuperAnii",
    startedAt: run?.startedAt ?? Date.now(),
    task: taskAlive ? run?.task : null,
    queue: run?.queue ?? [],
  };
  writeRun(healed);
  return healed;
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

/** Markiert den Live-Plan eines abgebrochenen Auftrags als „abgebrochen". */
export function markPlanCancelled(pid?: number | null): void {
  if (!pid) return;
  try {
    const raw = JSON.parse(readFileSync(PLAN_FILE, "utf8")) as Partial<TaskPlan>;
    if (raw?.pid !== pid) return;
    const next: TaskPlan = {
      ...(raw as TaskPlan),
      // Kein haengender Spinner: offene/in_progress Schritte gelten nach dem
      // Abbruch als offen, nicht als "laeuft noch".
      todos: (Array.isArray(raw.todos) ? raw.todos : []).map((todo) =>
        todo && todo.status === "in_progress" ? { ...todo, status: "pending" as const } : todo,
      ),
      current: "abgebrochen — vom Bediener gestoppt",
      updatedAt: Date.now(),
    };
    const tmp = `${PLAN_FILE}.${process.pid}.tmp`;
    writeFileSync(tmp, JSON.stringify(next));
    try {
      renameSync(tmp, PLAN_FILE);
    } catch {
      writeFileSync(PLAN_FILE, JSON.stringify(next));
    }
  } catch {
    /* Plan ist Deko */
  }
}

export function readTaskPlan(pid?: number | null): TaskPlan | null {
  if (!pid) return null;
  try {
    const raw = JSON.parse(readFileSync(PLAN_FILE, "utf8")) as Partial<TaskPlan>;
    if (raw?.pid !== pid) return null;
    const todos: PlanTodo[] = Array.isArray(raw.todos)
      ? raw.todos
          .filter((todo): todo is PlanTodo => Boolean(todo && typeof todo.text === "string" && todo.text.trim()))
          .slice(0, 12)
          .map((todo) => ({
            text: todo.text.trim().slice(0, 140),
            status: todo.status === "done" ? "done" : todo.status === "in_progress" ? "in_progress" : "pending",
          }))
      : [];
    return {
      pid: pid,
      title: typeof raw.title === "string" && raw.title.trim() ? raw.title.trim().slice(0, 80) : null,
      todos,
      current: typeof raw.current === "string" ? raw.current.trim().slice(0, 180) : "",
      updatedAt: typeof raw.updatedAt === "number" ? raw.updatedAt : undefined,
    };
  } catch {
    return null;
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

/** Wie lange ein abgeschlossener Auftrag noch als „aktuelle Aufgabe“ stehen darf. */
const FINISHED_TASK_TTL_MS = 30 * 60 * 1000;

/**
 * Auftrag, der wirklich noch zum laufenden Client gehört: Ein Eintrag aus einer
 * beendeten Sitzung (Prozess tot) oder ein längst abgeschlossener Auftrag ist
 * Geschichte und keine „aktuelle Aufgabe“ mehr.
 */
export function currentTask(run: ClientRun | null, now = Date.now()): TaskRecord | null {
  const task = run?.task;
  if (!task) return null;
  const alive = pidAlive(run?.pid);
  if (task.status === "queued") return alive || run?.mode === "service" ? task : null;
  if (task.status === "running") return alive ? task : null;
  if (!alive) return null;
  const ended = task.finishedAt ?? task.startedAt ?? 0;
  return now - ended <= FINISHED_TASK_TTL_MS ? task : null;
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
    ["-u", `${repoRoot()}/scripts/connector_agent.py`, "--task", text, "--max-steps", "24"],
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
  let lastLine = "";
  const take = (chunk: Buffer) => {
    buffer += chunk.toString("utf8");
    const parts = buffer.split("\n");
    buffer = parts.pop() ?? "";
    const lines = parts.map((line) => line.trimEnd()).filter((line) => line.length > 0);
    if (lines.length > 0) {
      appendTaskLog(lines);
      lastLine = lines[lines.length - 1] ?? lastLine;
    }
  };
  child.stdout?.on("data", take);
  child.stderr?.on("data", take);
  child.on("exit", (code) => {
    const current = readRun();
    // Ein abgebrochener Auftrag bleibt „cancelled" — der Exit darf ihn nicht
    // nachträglich als fehlgeschlagen überschreiben.
    if (!current?.task || current.task.pid !== child.pid || current.task.status !== "running") return;
    writeRun({
      ...current,
      task: {
        ...current.task,
        status: code === 0 ? "done" : "failed",
        detail: code === 0
          ? undefined
          : lastLine.startsWith("FAIL: ") ? lastLine.slice(6).slice(0, 240)
            : `Prozess endete mit Code ${code ?? "?"} — siehe Log.`,
        finishedAt: Date.now(),
      },
    });
    // Einen Tab braucht es dafür nicht: die nächste eingereihte Aufgabe startet
    // hier, nicht erst beim nächsten Poll einer offenen Seite.
    void pumpQueue().catch(() => undefined);
  });
  child.unref();

  writeRun({
    ...run,
    task: { text, status: "running", pid: child.pid, startedAt: Date.now(), firstLine },
  });
  return child.pid ?? null;
}

/* ------------------------------------------------------------- Warteschlange */

/**
 * Reihe eine Aufgabe ein (UX-4). Der Aufrufer hat schon geprüft, dass der
 * Client läuft; voll (5) oder kein Lauf heißt: abgelehnt.
 */
export function queueTask(text: string): { position: number } | { error: "no_run" | "queue_full" } {
  const run = readRun();
  if (!run || !pidAlive(run.pid)) return { error: "no_run" };
  const added = enqueue(run.queue, text);
  if (!added) return { error: "queue_full" };
  writeRun({ ...run, queue: added.queue });
  return { position: added.position };
}

let pumping = false;

/**
 * Startet die nächste wartende Aufgabe, wenn der Client im Spiel und der
 * Agent frei ist. Mehrfachaufrufe sind harmlos (laufende Sperre + frische
 * Datei nach dem Netzwerk-Aufruf). Rückgabe: der gestartete Text oder null.
 */
export async function pumpQueue(): Promise<string | null> {
  if (pumping) return null;
  pumping = true;
  try {
    const run = readRun();
    if (!run || !pidAlive(run.pid)) return null;

    // Selbstheilung: „queued"/„running" ohne lebenden Prozess (Web-Neustart,
    // alte Datei) — die eingereihte Aufgabe startet, die tote wird als
    // fehlgeschlagen abgeschlossen, damit die Warteschlange nicht hängt.
    if (run.task) {
      if (run.task.status === "queued" && !pidAlive(run.task.pid)) {
        const pid = startTaskProcess(run, run.task.text);
        if (!pid) writeRun({ ...run, task: { ...run.task, status: "failed", detail: "Agent-Prozess konnte nicht gestartet werden.", finishedAt: Date.now() } });
        return pid ? run.task.text : null;
      }
      if (run.task.status === "running" && !pidAlive(run.task.pid)) {
        writeRun({ ...run, task: { ...run.task, status: "failed", detail: "Prozess ist nicht mehr aktiv (unerwartet beendet).", finishedAt: Date.now() } });
      }
    }

    if (run.task && pidAlive(run.task.pid)) return null;
    if (!run.queue?.length) return null;

    const connectionInfo = await clientApi(run.port, "/connection");
    if (connectionInfo?.phase !== "PLAY") return null;

    // Nach dem Warten neu lesen: in der Zwischenzeit kann ein zweiter Aufruf
    // (Status-Poll, Aufgabe) etwas geändert haben.
    const fresh = readRun();
    if (!fresh || !pidAlive(fresh.pid)) return null;
    if (fresh.task && pidAlive(fresh.task.pid)) return null;
    const taken = shift(fresh.queue);
    if (!taken.next) return null;

    const pid = startTaskProcess({ ...fresh, queue: taken.queue }, taken.next.text);
    if (!pid) {
      writeRun({ ...fresh, queue: [taken.next, ...taken.queue] });
      return null;
    }
    appendTaskLog([`[queue] startet: ${taken.next.text}`]);
    return taken.next.text;
  } finally {
    pumping = false;
  }
}

/**
 * Ein Takt im Web-Prozess (wie der Live-Hub): auch wenn niemand eine Seite
 * offen hat, startet die nächste Aufgabe nach dem Ende der laufenden.
 */
if (typeof setInterval === "function" && process.env.AIBRAIN_QUEUE_PUMP !== "off") {
  const timer = setInterval(() => {
    void pumpQueue().catch(() => undefined);
  }, 2000);
  if (typeof timer.unref === "function") timer.unref();
}
