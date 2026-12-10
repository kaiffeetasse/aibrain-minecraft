/**
 * Account-Import aus einem Launcher (PrismLauncher, MultiMC, offizieller Launcher).
 *
 * Warum: Die Minecraft-API lehnt fremde Client-IDs ab (403 "Invalid app
 * registration"), bis Microsoft sie über ID@Xbox freigibt. Der Token, den der
 * eigene Launcher bereits hat, ist dagegen gültig — wir importieren ihn, statt
 * selbst einen zu erzeugen. Der Token wird gegen /minecraft/profile geprüft.
 */
import { mkdirSync, readFileSync, writeFileSync, chmodSync } from "node:fs";

import { exchangeMsaToken } from "./msauth";
import { join } from "node:path";

const DATA_DIR = process.env.AIBRAIN_DATA_DIR ?? join(process.cwd(), "data");
const STORE = join(DATA_DIR, "ms-accounts.json");

export type ImportedAccount = { name: string; uuid: string; accessToken: string; expiresAt: number };

type Candidate = { accessToken?: string; name?: string; uuid?: string; kind?: "mc" | "msa" };

/** Zieht Kandidaten aus beliebigen Launcher-Formen (Prism, MultiMC, offiziell). */
export function candidates(text: string): Candidate[] {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return [];
  }
  const found: Candidate[] = [];
  const seen = new Set<string>();

  const push = (value: unknown) => {
    if (!value || typeof value !== "object") return;
    const entry = value as Record<string, unknown>;
    const msa = entry.msa as Record<string, unknown> | undefined;
    const msaToken = pickString(msa?.token);
    const token =
      pickString(entry.accessToken) ??
      pickString(entry.access_token) ??
      pickString(entry.token) ??
      pickString((entry.ygg as Record<string, unknown> | undefined)?.token) ??
      msaToken;
    if (!token || seen.has(token)) return;
    seen.add(token);

    const profile = (entry.profile ?? entry.minecraftProfile ?? {}) as Record<string, unknown>;
    const name =
      pickString(profile.name) ??
      pickString(entry.username) ??
      pickString(entry.name) ??
      pickString((entry.ygg as Record<string, unknown> | undefined)?.displayName);
    const uuid =
      pickString(profile.id) ?? pickString(entry.uuid) ?? pickString(entry.id) ?? "";
    found.push({
      accessToken: token,
      name,
      uuid: uuid.replace(/-/g, ""),
      // MultiMC/Prism speichern bei MSA-Konten den Microsoft-Token, nicht den Minecraft-Token.
      kind: msaToken && token === msaToken ? "msa" : "mc",
    });
  };

  const walk = (node: unknown) => {
    if (!node || typeof node !== "object") return;
    if (Array.isArray(node)) {
      node.forEach(walk);
      return;
    }
    const obj = node as Record<string, unknown>;
    push(obj);
    for (const value of Object.values(obj)) walk(value);
  };

  walk(data);
  return found;
}

function pickString(value: unknown): string | undefined {
  return typeof value === "string" && value.trim() ? value.trim() : undefined;
}

/** Prüft den Token bei Mojang und liefert das echte Profil. */
export async function verifyToken(token: string): Promise<{ name: string; uuid: string }> {
  const response = await fetch("https://api.minecraftservices.com/minecraft/profile", {
    headers: { authorization: `Bearer ${token}` },
  });
  if (response.status === 401 || response.status === 403) {
    throw new Error("Der Token ist abgelaufen oder ungültig — bitte im Launcher neu anmelden.");
  }
  if (!response.ok) {
    throw new Error(`Minecraft-Profil nicht lesbar (HTTP ${response.status}).`);
  }
  const profile = (await response.json()) as { name?: string; id?: string };
  if (!profile.name || !profile.id) {
    throw new Error("Antwort ohne Profilname — Token gehört zu keinem Minecraft-Konto.");
  }
  return { name: profile.name, uuid: profile.id };
}

export async function importLauncherJson(text: string): Promise<{ name: string; uuid: string }> {
  const list = candidates(text);
  if (list.length === 0) {
    throw new Error(
      "Keine Zugangsdaten in der Datei gefunden. Erwartet wird accounts.json (Prism/MultiMC) " +
        "oder launcher_accounts.json (offizieller Launcher).",
    );
  }
  let lastError: Error | null = null;
  for (const candidate of list) {
    try {
      let profile: { name: string; uuid: string };
      let accessToken = candidate.accessToken as string;
      if (candidate.kind === "msa") {
        const exchanged = await exchangeMsaToken(accessToken);
        profile = { name: exchanged.name, uuid: exchanged.uuid };
        accessToken = exchanged.accessToken;
      } else {
        profile = await verifyToken(accessToken);
      }
      store({ name: profile.name, uuid: profile.uuid, accessToken });
      return profile;
    } catch (error) {
      lastError = error instanceof Error ? error : new Error(String(error));
    }
  }
  throw lastError ?? new Error("Import fehlgeschlagen.");
}

function store(account: { name: string; uuid: string; accessToken: string }) {
  mkdirSync(DATA_DIR, { recursive: true, mode: 0o700 });
  let data: Record<string, unknown> = {};
  try {
    data = JSON.parse(readFileSync(STORE, "utf8")) as Record<string, unknown>;
  } catch {
    /* neue Datei */
  }
  data[account.name.toLowerCase()] = {
    refreshToken: "",
    profile: { ...account, expiresAt: Date.now() + 23 * 60 * 60 * 1000 },
  };
  writeFileSync(STORE, JSON.stringify(data, null, 2), { mode: 0o600 });
  chmodSync(STORE, 0o600);
}
