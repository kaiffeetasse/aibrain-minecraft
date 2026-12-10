/**
 * Welchen Port darf ein frisch gestarteter Client belegen (Known Issue 31)?
 *
 * Der Dienst-Client (`aibrain-client.service`) hält 18799 fest. Ein Spawn für
 * einen *anderen* Server darf ihn nicht anfassen: vorher lief `launch_fabric.py`
 * blind auf 18799 und der zweite Client starb beim Binden — der Nutzer sah nur
 * „Client nicht erreichbar". Jetzt bekommt jeder Spawn den ersten freien Port
 * ab 18799+1; der Dienst bleibt unangetastet.
 */
import { createServer } from "node:net";

/** Kann `port` auf `host` gebunden werden? `true` = frei. */
export function portFree(port: number, host = "127.0.0.1"): Promise<boolean> {
  return new Promise((resolve) => {
    const server = createServer();
    server.once("error", () => resolve(false));
    server.once("listening", () => server.close(() => resolve(true)));
    try {
      server.listen(port, host);
    } catch {
      resolve(false);
    }
  });
}

/** Erster freier Port in `start+1 … start+tries`; wirft, wenn keiner frei ist. */
export async function pickFreePort(start: number, tries = 20, host = "127.0.0.1"): Promise<number> {
  for (let offset = 1; offset <= tries; offset += 1) {
    const candidate = start + offset;
    if (await portFree(candidate, host)) return candidate;
  }
  throw new Error(`kein freier Client-Port zwischen ${start + 1} und ${start + tries}`);
}
