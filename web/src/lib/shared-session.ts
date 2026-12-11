import { randomUUID } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/**
 * Eine Session für alle (PO 2026-12-11).
 *
 * Vorher hatte jeder Browser seine eigene Session, eigene Rollen und eigenes
 * Kontingent — das Produkt ist aber *ein* Agent, der *eine* Welt bespielt.
 * Deshalb gibt es genau einen Datensatz: wer die Seite öffnet, sieht dieselbe
 * Session und steuert denselben Agenten. Wer zusieht, wird gezählt (Präsenz),
 * damit sichtbar ist, dass mehrere Leute dieselbe Session bedienen.
 */

export type SharedSession = {
  /** Stabile Kennung der einen Session. */
  id: string;
  /** Wann sie begann (ms). */
  startedAt: number;
  /** Zuletzt gesehen (ms) — ein Lauf ohne Lebenszeichen ist erkennbar. */
  lastSeen: number;
  server: string;
  account: string;
  note?: string;
};

function dataDir(): string {
  return process.env.AIBRAIN_DATA_DIR ?? join(process.cwd(), "data");
}

function file(): string {
  return join(dataDir(), "shared-session.json");
}

/** Die eine Session; wird beim ersten Zugriff angelegt. */
export function sharedSession(): SharedSession {
  const path = file();
  try {
    if (existsSync(path)) {
      const parsed = JSON.parse(readFileSync(path, "utf8")) as SharedSession;
      if (parsed?.id) return parsed;
    }
  } catch {
    /* beschädigte Datei wird ersetzt */
  }
  const fresh: SharedSession = {
    id: randomUUID(),
    startedAt: Date.now(),
    lastSeen: Date.now(),
    server: "",
    account: "",
  };
  try {
    mkdirSync(dataDir(), { recursive: true });
    writeFileSync(path, `${JSON.stringify(fresh, null, 2)}\n`, { mode: 0o600 });
  } catch {
    /* ohne Platte gilt die Session trotzdem für diesen Prozess */
  }
  return fresh;
}

/** Laufende Session fortschreiben (Server, Konto, letztes Lebenszeichen). */
export function touchSharedSession(update: Partial<Pick<SharedSession, "server" | "account" | "note">>): SharedSession {
  const current = sharedSession();
  const next: SharedSession = { ...current, ...update, lastSeen: Date.now() };
  try {
    mkdirSync(dataDir(), { recursive: true });
    writeFileSync(file(), `${JSON.stringify(next, null, 2)}\n`, { mode: 0o600 });
  } catch {
    /* nicht kritisch */
  }
  return next;
}

/** Präsenz: wie viele Leute sehen gerade zu (Fenster 20 s). */
const viewers = new Map<string, number>();
const VIEWER_WINDOW_MS = 20_000;

export function touchViewer(key: string, now = Date.now()): number {
  viewers.set(key, now);
  for (const [id, seen] of viewers) {
    if (now - seen > VIEWER_WINDOW_MS) viewers.delete(id);
  }
  return viewers.size;
}

export function viewerCount(now = Date.now()): number {
  for (const [id, seen] of viewers) {
    if (now - seen > VIEWER_WINDOW_MS) viewers.delete(id);
  }
  return viewers.size;
}
