import { connection } from "next/server";

import { guardRead } from "@/lib/guard";

/**
 * Live-Log für die Konsole: ein Strom aus allen Spuren des Laufs.
 *
 * Quellen (alle im Repo unter `state/`, plus die Aufgaben-Ausgabe des Web-Prozesses):
 *   agent-YYYY-MM-DD.jsonl   LLM-Anfragen/-Antworten, Tool-Aufrufe, Lauf-Start/-Ende
 *   motion-YYYY-MM-DD.jsonl  Positionen, Sprünge, Reconnects
 *   rcon.jsonl               jeder RCON-Befehl
 *   data/client-task.log     stdout des Agenten (menschlich lesbar)
 *
 * Der Rückblick wird zeitlich gemischt und nach Relevanz begrenzt: Bewegung
 * (2 Zeilen/s) und alte Aufgaben-Ausgabe dürfen die interessanten Spuren
 * nicht verdrängen. Danach wird über Byte-Offsets angehängt, was neu dazukommt.
 */

const POLL_MS = 500;
const TAIL: Record<string, number> = { agent: 120, motion: 24, rcon: 80, tasklog: 60 };
/** Identische Bewegungszeilen (nur ts anders) nur einmal zeigen. */
const MOTION_DEDUPE = true;

type Source = { path: string; kind: string };

function stateDir(): string {
  return process.env.AIBRAIN_STATE_DIR ?? `${process.env.AIBRAIN_REPO_DIR ?? "/home/kai/workspace/minecraft-aibrain"}/state`;
}

function dataDir(): string {
  return process.env.AIBRAIN_DATA_DIR ?? `${process.env.AIBRAIN_REPO_DIR ?? "/home/kai/workspace/minecraft-aibrain"}/web/data`;
}

function today(): string {
  return new Date().toISOString().slice(0, 10);
}

/** Zeitstempel einer Zeile: `ts` im JSON oder Epoch-Präfix im Aufgaben-Log. */
function lineTime(kind: string, line: string): number {
  if (kind === "tasklog") {
    const match = /^(\d{12,})\t/.exec(line);
    return match ? Number(match[1]) : 0;
  }
  const match = /"ts"\s*:\s*"([^"]+)"/.exec(line);
  if (match) {
    const value = Date.parse(match[1]);
    if (Number.isFinite(value)) return value;
  }
  return 0;
}

/** Vergleichsschlüssel ohne Zeitstempel — gleiche Position/gleiches Kommando = gleiche Zeile. */
function motionKey(line: string): string {
  return line.replace(/"ts"\s*:\s*"[^"]*"/, "").replace(/\s+/g, " ").trim();
}

function rconKey(line: string): string {
  const match = /"command"\s*:\s*"((?:[^"\\]|\\.)*)"/.exec(line);
  return match ? match[1] : motionKey(line);
}

function dedupeKey(kind: string, line: string): string {
  return kind === "rcon" ? rconKey(line) : motionKey(line);
}

async function readSlice(path: string, offset: number): Promise<{ lines: string[]; offset: number }> {
  const { open } = await import("node:fs/promises");
  try {
    const handle = await open(path, "r");
    try {
      const stat = await handle.stat();
      if (stat.size <= offset) return { lines: [], offset };
      const length = stat.size - offset;
      const buffer = Buffer.alloc(length);
      await handle.read(buffer, 0, length, offset);
      const text = buffer.toString("utf8");
      const complete = text.lastIndexOf("\n");
      if (complete < 0) return { lines: [], offset };
      return {
        lines: text.slice(0, complete).split("\n").filter(Boolean),
        offset: offset + Buffer.byteLength(text.slice(0, complete + 1), "utf8"),
      };
    } finally {
      await handle.close();
    }
  } catch {
    return { lines: [], offset };
  }
}

async function history(path: string, lines: number): Promise<{ rows: string[]; offset: number }> {
  const { open } = await import("node:fs/promises");
  try {
    const handle = await open(path, "r");
    try {
      const stat = await handle.stat();
      const window = Math.min(stat.size, 256 * 1024);
      const buffer = Buffer.alloc(window);
      await handle.read(buffer, 0, window, stat.size - window);
      const rows = buffer.toString("utf8").split("\n").filter(Boolean).slice(-lines);
      return { rows, offset: stat.size };
    } finally {
      await handle.close();
    }
  } catch {
    return { rows: [], offset: 0 };
  }
}

/** Aufeinanderfolgende gleiche Zustände/Kommandos zusammenfassen. */
function dedupeRuns(kind: string, rows: string[]): string[] {
  if (!MOTION_DEDUPE) return rows;
  const out: string[] = [];
  let last = "";
  for (const row of rows) {
    const key = dedupeKey(kind, row);
    if (key === last) continue;
    last = key;
    out.push(row);
  }
  return out;
}

export async function GET(request: Request) {
  await connection();
  const denied = guardRead(request, "/api/logs", "status");
  if (denied) return denied;

  const day = today();
  const dir = stateDir();
  const sources: Source[] = [
    { path: `${dir}/agent-${day}.jsonl`, kind: "agent" },
    { path: `${dir}/motion-${day}.jsonl`, kind: "motion" },
    { path: `${dir}/rcon.jsonl`, kind: "rcon" },
    { path: `${dataDir()}/client-task.log`, kind: "tasklog" },
  ];

  const encoder = new TextEncoder();
  let closed = false;

  const stream = new ReadableStream({
    async start(controller) {
      const send = (kind: string, line: string) => {
        if (closed) return;
        controller.enqueue(encoder.encode(`data: ${JSON.stringify({ ts: Date.now(), kind, line })}\n\n`));
      };

      const offsets = new Map<string, number>();
      const lastKeys: Record<string, string> = {};
      const staleBefore = Date.now() - 24 * 60 * 60 * 1000;
      type Entry = { kind: string; line: string; time: number };
      const merged: Entry[] = [];

      for (const source of sources) {
        const { rows, offset } = await history(source.path, TAIL[source.kind] ?? 80);
        offsets.set(source.path, offset);
        const kept = dedupeRuns(source.kind, rows);
        for (const row of kept) {
          const time = lineTime(source.kind, row);
          // Aufgaben-Ausgabe von alten Läufen (Tage alt) gehört nicht in den Rückblick.
          if (source.kind === "tasklog" && time > 0 && time < staleBefore) continue;
          merged.push({ kind: source.kind, line: row, time });
        }
      }
      merged.sort((a, b) => a.time - b.time);
      for (const entry of merged) {
        if (entry.kind === "motion" || entry.kind === "rcon") lastKeys[entry.kind] = dedupeKey(entry.kind, entry.line);
        send(entry.kind, entry.line);
      }

      const timer = setInterval(async () => {
        if (closed) return;
        for (const source of sources) {
          const offset = offsets.get(source.path) ?? 0;
          const { lines, offset: next } = await readSlice(source.path, offset);
          offsets.set(source.path, next);
          for (const line of lines) {
            if (source.kind === "motion" || source.kind === "rcon") {
              const key = dedupeKey(source.kind, line);
              if (key === lastKeys[source.kind]) continue;
              lastKeys[source.kind] = key;
            }
            send(source.kind, line);
          }
        }
      }, POLL_MS);

      request.signal.addEventListener("abort", () => {
        closed = true;
        clearInterval(timer);
        try {
          controller.close();
        } catch {
          /* schon zu */
        }
      });
    },
    cancel() {
      closed = true;
    },
  });

  return new Response(stream, {
    headers: {
      "content-type": "text/event-stream; charset=utf-8",
      "cache-control": "no-store, no-transform",
      connection: "keep-alive",
    },
  });
}
