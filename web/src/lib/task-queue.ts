/**
 * UX-4: Warteschlange für den zweiten Auftrag.
 *
 * Bisher antwortete `/api/agent/task` auf eine Aufgabe während eines Laufs mit
 * 409 „belegt" — der Nutzer musste warten und den Text behalten. Jetzt landet
 * die Aufgabe in einer kurzen Warteschlange am Lauf (`client-run.json`) und
 * startet von selbst, sobald der Client wieder frei ist. Bewusst klein (5) und
 * FIFO: ein Versehen darf den Client nicht mit Arbeit fluten.
 *
 * Die Logik hier ist rein (keine Datei, kein Prozess), damit die Reihenfolge
 * und der Deckel testbar bleiben; der Lauf in `agent-run.ts` speichert nur.
 */
export type QueuedTask = {
  text: string;
  /** Wann der Nutzer sie eingereiht hat (für „wartet seit 0:12"). */
  addedAt: number;
};

export const QUEUE_LIMIT = 5;

/** Hängt eine Aufgabe an; `null` heißt: Warteschlange ist voll. */
export function enqueue(
  queue: QueuedTask[] | undefined,
  text: string,
  now = Date.now(),
): { queue: QueuedTask[]; position: number } | null {
  const current = queue ?? [];
  if (current.length >= QUEUE_LIMIT) return null;
  const next = [...current, { text, addedAt: now }];
  return { queue: next, position: next.length };
}

/** Nimmt die älteste Aufgabe vorne weg (FIFO); `next: null` heißt: leer. */
export function shift(queue: QueuedTask[] | undefined): { queue: QueuedTask[]; next: QueuedTask | null } {
  const current = queue ?? [];
  if (current.length === 0) return { queue: [], next: null };
  const [next, ...rest] = current;
  return { queue: rest, next };
}

/**
 * Kurztext für die Statuszeile: „1 Aufgabe wartet" / „2 Aufgaben warten".
 * `text` der ersten Aufgabe bleibt im Chat; hier zählt nur, dass etwas wartet.
 */
export function queueLabel(queue: QueuedTask[] | undefined): string | null {
  const count = queue?.length ?? 0;
  if (count === 0) return null;
  return count === 1 ? "1 Aufgabe wartet" : `${count} Aufgaben warten`;
}
