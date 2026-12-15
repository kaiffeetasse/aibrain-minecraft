import { randomUUID } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import { readRun, type ClientRun } from "./agent-run";

/**
 * Agenten-Instanzen: eine kleine Liste von Konfigurationen (Name, Server,
 * Spezialisierung). Die laufende Verbindung selbst steht in client-run.json —
 * die Instanz ist nur die Konfiguration, mit der der Client verbindet.
 *
 * Beim ersten Zugriff wird die gerade verbundene Instanz übernommen, damit
 * die Übersicht nie leer startet, obwohl schon ein Client läuft.
 */
export type Instance = {
  id: string;
  name: string;
  server: string;
  /** Rollen-ID aus /api/roles, `allrounder` = Alleskönner. */
  role: string;
  createdAt: number;
};

export const LOCAL_ID = "local";

function dataDir(): string {
  return process.env.AIBRAIN_DATA_DIR ?? join(process.cwd(), "data");
}

export function instancesFile(): string {
  return join(dataDir(), "instances.json");
}

function save(all: Instance[]): void {
  try {
    mkdirSync(dataDir(), { recursive: true, mode: 0o700 });
    writeFileSync(instancesFile(), `${JSON.stringify(all, null, 2)}\n`);
  } catch {
    /* ohne Platte bleibt die Liste in dieser Antwort erhalten */
  }
}

function seed(): Instance {
  const run = readRun();
  return {
    id: LOCAL_ID,
    name: run?.account ?? "SuperAnii",
    server: run?.server ?? "mc.kai.gg",
    role: "allrounder",
    createdAt: run?.startedAt ?? Date.now(),
  };
}

export function loadInstances(): Instance[] {
  if (existsSync(instancesFile())) {
    try {
      const parsed = JSON.parse(readFileSync(instancesFile(), "utf8")) as unknown;
      if (Array.isArray(parsed) && parsed.every((item) => item && typeof (item as Instance).id === "string")) {
        return parsed as Instance[];
      }
    } catch {
      /* beschädigte Datei → neu aufsetzen */
    }
  }
  const fresh = [seed()];
  save(fresh);
  return fresh;
}

export function getInstance(id: string): Instance | null {
  return loadInstances().find((instance) => instance.id === id) ?? null;
}

export function createInstance(input: { name: string; server: string; role: string }): Instance {
  const all = loadInstances();
  const instance: Instance = {
    id: `i-${randomUUID().slice(0, 8)}`,
    name: input.name,
    server: input.server,
    role: input.role,
    createdAt: Date.now(),
  };
  save([...all, instance]);
  return instance;
}

export function updateInstance(id: string, patch: { server?: string; name?: string; role?: string }): Instance | null {
  const all = loadInstances();
  const index = all.findIndex((instance) => instance.id === id);
  if (index < 0) return null;
  const next: Instance = {
    ...all[index],
    ...(patch.server ? { server: patch.server } : {}),
    ...(patch.name ? { name: patch.name } : {}),
    ...(patch.role ? { role: patch.role } : {}),
  };
  all[index] = next;
  save(all);
  return next;
}

export function deleteInstance(id: string): boolean {
  const all = loadInstances();
  const rest = all.filter((instance) => instance.id !== id);
  if (rest.length === all.length) return false;
  save(rest);
  return true;
}

/** Ist diese Instanz die gerade verbundene? Vergleich über Server-Adresse. */
export function isRunning(instance: Instance, run: ClientRun | null): boolean {
  return Boolean(run && run.server === instance.server);
}
