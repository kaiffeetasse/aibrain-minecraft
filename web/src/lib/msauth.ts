/**
 * Microsoft-Login für den Client-Agenten (CON-1, ersetzt RCON/Mod).
 *
 * Ablauf (Device-Code, kein Passwort im Browser):
 *   1. startDeviceLogin()  -> Code + https://microsoft.com/link, Nutzer bestätigt dort
 *   2. pollDeviceLogin()   -> MS-Token, danach Xbox-Live -> XSTS -> Minecraft
 *   3. refresh()           -> neuer MS-Token aus dem Refresh-Token
 *
 * Konfiguration: MS_CLIENT_ID (Azure-App, öffentlicher Client, Device-Code erlaubt).
 * Ohne Client-ID antwortet die API mit 503 und einer Anleitung — nie mit einem Fake-Erfolg.
 */
import { mkdirSync, readFileSync, writeFileSync, existsSync, chmodSync } from "node:fs";
import { join } from "node:path";

const AUTHORITY =
  (process.env.MS_AUTHORITY ?? "https://login.microsoftonline.com/consumers/oauth2/v2.0").trim();
const SCOPE = (process.env.MS_SCOPE ?? "XboxLive.signin offline_access").trim();
const DATA_DIR = process.env.AIBRAIN_DATA_DIR ?? join(process.cwd(), "data");
const STORE = join(DATA_DIR, "ms-accounts.json");

export type MsProfile = { name: string; uuid: string; accessToken: string; expiresAt: number };
export type DeviceStart = {
  id: string;
  userCode: string;
  verificationUri: string;
  expiresIn: number;
  interval: number;
  message: string;
};

type Stored = { refreshToken: string; profile: MsProfile };

export function clientId(): string {
  return (process.env.MS_CLIENT_ID ?? "").trim();
}

export function configured(): boolean {
  return clientId().length > 0;
}

const pending = new Map<string, { deviceCode: string; interval: number; expiresAt: number }>();
const PENDING_FILE = join(DATA_DIR, "ms-pending.json");

function loadPending() {
  try {
    const raw = JSON.parse(readFileSync(PENDING_FILE, "utf8")) as Record<
      string,
      { deviceCode: string; interval: number; expiresAt: number }
    >;
    for (const [id, entry] of Object.entries(raw)) {
      if (entry.expiresAt > Date.now()) pending.set(id, entry);
    }
  } catch {
    /* keine Datei = nichts zu laden */
  }
}

function savePending() {
  try {
    mkdirSync(DATA_DIR, { recursive: true, mode: 0o700 });
    writeFileSync(PENDING_FILE, JSON.stringify(Object.fromEntries(pending), null, 2), { mode: 0o600 });
    chmodSync(PENDING_FILE, 0o600);
  } catch {
    /* Persistenz ist Komfort, kein Muss */
  }
}

loadPending();

function readStore(): Record<string, Stored> {
  try {
    return JSON.parse(readFileSync(STORE, "utf8")) as Record<string, Stored>;
  } catch {
    return {};
  }
}

function writeStore(store: Record<string, Stored>) {
  mkdirSync(DATA_DIR, { recursive: true, mode: 0o700 });
  writeFileSync(STORE, JSON.stringify(store, null, 2), { mode: 0o600 });
  chmodSync(STORE, 0o600);
}

async function postForm(url: string, body: Record<string, string>) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams(body).toString(),
  });
  return parseJson(response);
}

/** Liest die Antwort als Text und parst sie; leere Antworten werden zur Diagnose. */
async function parseJson(response: Response) {
  const text = await response.text();
  let json: Record<string, unknown> = {};
  try {
    json = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    throw new Error(
      `Unerwartete Antwort (HTTP ${response.status}): ${text.slice(0, 160) || "<leer>"}`,
    );
  }
  if (!text) {
    throw new Error(`Leere Antwort von ${new URL(response.url).host} (HTTP ${response.status})`);
  }
  return { status: response.status, json };
}

export async function startDeviceLogin(): Promise<DeviceStart> {
  const id = crypto.randomUUID();
  const { status, json } = await postForm(`${AUTHORITY}/devicecode`, {
    client_id: clientId(),
    scope: SCOPE,
  });
  if (status !== 200) {
    throw new Error(
      `Microsoft lehnt die App ab (${status}): ${String(json.error_description ?? json.error ?? "unbekannt")}`,
    );
  }
  const interval = Number(json.interval ?? 5);
  pending.set(id, {
    deviceCode: String(json.device_code),
    interval,
    expiresAt: Date.now() + Number(json.expires_in ?? 900) * 1000,
  });
  savePending();
  return {
    id,
    userCode: String(json.user_code),
    verificationUri: String(json.verification_uri),
    expiresIn: Number(json.expires_in ?? 900),
    interval,
    message: String(json.message ?? ""),
  };
}

type PollResult =
  | { state: "pending" }
  | { state: "slow_down" }
  | { state: "expired" }
  | { state: "done"; profile: MsProfile }
  | { state: "error"; detail: string };

/** Pollt den zuletzt gestarteten Login (die UI hat die id evtl. nicht mehr). */
export async function pollLatest(): Promise<PollResult> {
  const ids = [...pending.keys()];
  if (ids.length === 0) return { state: "expired" };
  return pollDeviceLogin(ids[ids.length - 1]);
}

export async function pollDeviceLogin(id: string): Promise<PollResult> {
  const entry = pending.get(id);
  if (!entry) return { state: "expired" };
  if (Date.now() > entry.expiresAt) {
    pending.delete(id);
    savePending();
    return { state: "expired" };
  }
  const { status, json } = await postForm(`${AUTHORITY}/token`, {
    client_id: clientId(),
    grant_type: "urn:ietf:params:oauth:grant-type:device_code",
    device_code: entry.deviceCode,
  });
  if (status === 200) {
    pending.delete(id);
    savePending();
    // Erst den MS-Refresh-Token sichern: scheitert Xbox/Minecraft, ist der
    // Login trotzdem nicht verloren (2026-12-10: Token wurde verworfen).
    const key = "pending-ms";
    const store = readStore();
    store[key] = {
      refreshToken: String(json.refresh_token ?? ""),
      profile: { name: key, uuid: "", accessToken: "", expiresAt: 0 },
    };
    writeStore(store);
    try {
      const profile = await minecraftFromMs(String(json.access_token), String(json.refresh_token ?? ""));
      return { state: "done", profile };
    } catch (error) {
      return { state: "error", detail: error instanceof Error ? error.message : String(error) };
    }
  }
  const error = String(json.error ?? "");
  if (error === "authorization_pending") return { state: "pending" };
  if (error === "slow_down") return { state: "slow_down" };
  if (error === "expired_token") {
    pending.delete(id);
    savePending();
    return { state: "expired" };
  }
  return { state: "error", detail: String(json.error_description ?? error ?? `HTTP ${status}`) };
}

async function xboxLive(msAccessToken: string) {
  // Xbox Live erwartet JSON, nicht form-urlencoded (2026-12-10: 400 mit leerem Body).
  const response = await fetch("https://user.auth.xboxlive.com/user/authenticate", {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify({
      Properties: {
        AuthMethod: "RPS",
        SiteName: "user.auth.xboxlive.com",
        RpsTicket: `d=${msAccessToken}`,
      },
      RelyingParty: "http://auth.xboxlive.com",
      TokenType: "JWT",
    }),
  });
  const { status, json } = await parseJson(response);
  if (status !== 200) {
    throw new Error(`Xbox-Live-Anmeldung fehlgeschlagen (${status}): ${JSON.stringify(json).slice(0, 140)}`);
  }
  return String(json.Token);
}

async function xsts(xblToken: string) {
  const response = await fetch("https://xsts.auth.xboxlive.com/xsts/authorize", {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify({
      Properties: { SandboxId: "RETAIL", UserTokens: [xblToken] },
      RelyingParty: "rp://api.minecraftservices.com/",
      TokenType: "JWT",
    }),
  });
  const { json } = await parseJson(response);
  if (!response.ok) {
    const xerr = String(json.XErr ?? "");
    const hint =
      xerr === "2148916233"
        ? "Dieses Microsoft-Konto hat kein Xbox-Profil. Einmal auf xbox.com anmelden."
        : xerr === "2148916238"
          ? "Das Konto ist als Kind markiert und braucht eine Familienfreigabe."
          : `XSTS-Fehler ${xerr || response.status}`;
    throw new Error(hint);
  }
  // DisplayClaims ist ein Objekt {xui: [{uhs}]}, kein Array (2026-12-10).
  const claims = json.DisplayClaims as { xui?: { uhs?: string }[] } | undefined;
  const uhs = claims?.xui?.[0]?.uhs;
  if (!uhs) {
    throw new Error(`XSTS-Antwort ohne uhs: ${JSON.stringify(json).slice(0, 160)}`);
  }
  return { token: String(json.Token), uhs };
}

async function minecraftFromMs(msAccessToken: string, refreshToken: string): Promise<MsProfile> {
  const userHash = await xsts(await xboxLive(msAccessToken));
  const login = await fetch("https://api.minecraftservices.com/authentication/login_with_xbox", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ identityToken: `XBL3.0 x=${userHash.uhs};${userHash.token}` }),
  });
  const loginBody = await parseJson(login);
  const loginJson = loginBody.json as { access_token?: string; error?: string; errorMessage?: string };
  if (!login.ok || !loginJson.access_token) {
    throw new Error(
      `Minecraft-Login fehlgeschlagen (${login.status}): ` +
        `${loginJson.error ?? ""} ${loginJson.errorMessage ?? ""} ${JSON.stringify(loginJson).slice(0, 200)}`.trim(),
    );
  }
  const accessToken = loginJson.access_token;
  const profileResponse = await fetch("https://api.minecraftservices.com/minecraft/profile", {
    headers: { authorization: `Bearer ${accessToken}` },
  });
  if (!profileResponse.ok) {
    throw new Error("Dieses Konto besitzt kein Minecraft (Java Edition).");
  }
  const profile = (await profileResponse.json()) as { name: string; id: string };
  const result: MsProfile = {
    name: profile.name,
    uuid: profile.id,
    accessToken,
    expiresAt: Date.now() + 11 * 60 * 60 * 1000,
  };
  const store = readStore();
  store[profile.name.toLowerCase()] = { refreshToken, profile: result };
  writeStore(store);
  return result;
}

export function savedAccount(): { name: string; uuid: string } | null {
  const store = readStore();
  const first = Object.entries(store).find(([key, value]) => !key.startsWith("pending") && value.profile.uuid)?.[1];
  return first ? { name: first.profile.name, uuid: first.profile.uuid } : null;
}

export function accountToken(name: string): string | null {
  const store = readStore();
  const entry = store[name.toLowerCase()];
  if (!entry) return null;
  if (entry.profile.expiresAt > Date.now() + 60_000) return entry.profile.accessToken;
  return null;
}

/** Erneuert den Minecraft-Token über das gespeicherte Refresh-Token. */
export async function refreshAccount(name: string): Promise<MsProfile | null> {
  const store = readStore();
  const key = name.toLowerCase();
  const entry = store[key];
  if (!entry?.refreshToken) return null;
  const { status, json } = await postForm(`${AUTHORITY}/token`, {
    client_id: clientId(),
    grant_type: "refresh_token",
    refresh_token: entry.refreshToken,
    scope: SCOPE,
  });
  if (status !== 200) {
    delete store[key];
    writeStore(store);
    return null;
  }
  return minecraftFromMs(String(json.access_token), String(json.refresh_token ?? entry.refreshToken));
}

/** Wiederholt die Minecraft-Kette mit dem gesicherten MS-Token (ohne neuen Code). */
export async function retryWithSavedMsToken(): Promise<{ ok: boolean; detail?: string; name?: string }> {
  const store = readStore();
  const entry = store["pending-ms"];
  if (!entry?.refreshToken) return { ok: false, detail: "kein gesicherter Microsoft-Token" };
  const { status, json } = await postForm(`${AUTHORITY}/token`, {
    client_id: clientId(),
    grant_type: "refresh_token",
    refresh_token: entry.refreshToken,
    scope: SCOPE,
  });
  if (status !== 200) {
    return { ok: false, detail: `Microsoft-Refresh fehlgeschlagen (${status}): ${JSON.stringify(json).slice(0, 140)}` };
  }
  const profile = await minecraftFromMs(
    String(json.access_token),
    String(json.refresh_token ?? entry.refreshToken),
  );
  delete store["pending-ms"];
  writeStore(store);
  return { ok: true, name: profile.name };
}

/**
 * Tauscht einen Microsoft-Token (z. B. aus MultiMC `accounts[].msa.token`) in
 * einen Minecraft-Token. Der Token stammt aus dem Launcher des Nutzers; für die
 * Minecraft-API zählt, welche App ihn ausgestellt hat (ID@Xbox-Freigabe).
 */
export async function exchangeMsaToken(msToken: string): Promise<{ name: string; uuid: string; accessToken: string }> {
  const userHash = await xsts(await xboxLive(msToken));
  const login = await fetch("https://api.minecraftservices.com/authentication/login_with_xbox", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ identityToken: `XBL3.0 x=${userHash.uhs};${userHash.token}` }),
  });
  const body = await parseJson(login);
  const json = body.json as { access_token?: string; errorMessage?: string };
  if (!login.ok || !json.access_token) {
    throw new Error(
      `Minecraft lehnt den Launcher-Token ab (${login.status}): ${json.errorMessage ?? JSON.stringify(json).slice(0, 140)}`,
    );
  }
  const profileResponse = await fetch("https://api.minecraftservices.com/minecraft/profile", {
    headers: { authorization: `Bearer ${json.access_token}` },
  });
  if (!profileResponse.ok) throw new Error("Dieses Konto besitzt kein Minecraft (Java Edition).");
  const profile = (await profileResponse.json()) as { name: string; id: string };
  return { name: profile.name, uuid: profile.id, accessToken: json.access_token };
}
