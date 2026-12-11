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
 * Erst kommen die letzten Zeilen als Rückblick, dann wird angehängt, was neu
 * dazukommt. Gelesen wird über Byte-Offsets — kein erneutes Einlesen der Datei.
 */

const TAIL_LINES = 120;
const POLL_MS = 500;

type Source = { path: string; kind: string };

function stateDir(): string {
  return process.env.AIBRAIN_STATE_DIR ?? `${process.env.AIBRAIN_REPO_DIR ?? "/home/kai/workspace/minecraft-aibrain"}/state`;
}

function today(): string {
  return new Date().toISOString().slice(0, 10);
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
    { path: `${process.env.AIBRAIN_DATA_DIR ?? `${process.env.AIBRAIN_REPO_DIR ?? "/home/kai/workspace/minecraft-aibrain"}/web/data`}/client-task.log`, kind: "tasklog" },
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
      for (const source of sources) {
        const { rows, offset } = await history(source.path, TAIL_LINES);
        offsets.set(source.path, offset);
        for (const row of rows) send(source.kind, row);
      }

      const timer = setInterval(async () => {
        if (closed) return;
        for (const source of sources) {
          const offset = offsets.get(source.path) ?? 0;
          const { lines, offset: next } = await readSlice(source.path, offset);
          offsets.set(source.path, next);
          for (const line of lines) send(source.kind, line);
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
