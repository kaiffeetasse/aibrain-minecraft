import { mkdirSync, readFileSync, renameSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/**
 * Gedächtnis des Agenten: dauerhafte Präferenzen des Spielers als einfache
 * Markdown-Liste (`data/agent-memory.md`). Wird in den Einstellungen der Konsole
 * bearbeitet, vom Aufgaben-Agenten (`scripts/connector_agent.py`) bei jeder
 * Aufgabe als Systemvorgabe gelesen und kann dort per `remember`-Tool ergänzt
 * werden.
 */

const DATA_DIR = process.env.AIBRAIN_DATA_DIR ?? join(process.cwd(), "data");
const MEMORY_FILE = join(DATA_DIR, "agent-memory.md");

export const MEMORY_MAX_CHARS = 4000;

export type AgentMemory = { text: string; updatedAt: number | null };

export function readMemory(): AgentMemory {
  try {
    const text = readFileSync(MEMORY_FILE, "utf8")
      .replace(/\r\n/g, "\n")
      .trim()
      .slice(0, MEMORY_MAX_CHARS);
    return { text, updatedAt: Math.round(statSync(MEMORY_FILE).mtimeMs) };
  } catch {
    return { text: "", updatedAt: null };
  }
}

export function writeMemory(text: string): AgentMemory {
  const clean = text.replace(/\r\n/g, "\n").trim().slice(0, MEMORY_MAX_CHARS);
  mkdirSync(DATA_DIR, { recursive: true, mode: 0o700 });
  const tmp = `${MEMORY_FILE}.${process.pid}.tmp`;
  writeFileSync(tmp, clean ? `${clean}\n` : "", "utf8");
  renameSync(tmp, MEMORY_FILE);
  return { text: clean, updatedAt: Date.now() };
}
