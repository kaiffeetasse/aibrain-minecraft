import { HOST_PATTERN } from "./host-pattern";

/**
 * The one-field entry (WEB-8): one address in, everything else derived.
 *
 * Accepts what people actually paste — `mc.example.com`, `host:25566`,
 * `https://mc.example.com/` — and maps the game port to the RCON port that
 * belongs to it on a standard setup (`port - 25565 + 25575`). The RCON port can
 * be overridden in the details drawer for servers with a custom port.
 */

export const DEFAULT_GAME_PORT = 25565;
export const DEFAULT_RCON_PORT = 25575;

export type EntryTarget = {
  /** Normalised `host` or `host:port`, shown back to the user. */
  address: string;
  host: string;
  gamePort: number;
  rconHost: string;
  rconPort: number;
};

export type ParseResult = { ok: true; value: EntryTarget } | { ok: false; error: "invalid_address" | "invalid_port" };

export function parseEntryAddress(input: string, rconPortOverride?: number | null): ParseResult {
  let value = input.trim();
  value = value.replace(/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//, "");
  value = value.replace(/[/?#].*$/, "");
  if (!value) return { ok: false, error: "invalid_address" };

  let host = value;
  let gamePort = DEFAULT_GAME_PORT;
  const colon = value.lastIndexOf(":");
  if (colon > -1 && value.indexOf(":") === colon) {
    host = value.slice(0, colon);
    const raw = value.slice(colon + 1);
    if (!/^\d{1,5}$/.test(raw)) return { ok: false, error: "invalid_port" };
    gamePort = Number(raw);
    if (gamePort < 1 || gamePort > 65535) return { ok: false, error: "invalid_port" };
  }
  if (!HOST_PATTERN.test(host)) return { ok: false, error: "invalid_address" };

  const derived = gamePort - DEFAULT_GAME_PORT + DEFAULT_RCON_PORT;
  const rconPort = rconPortOverride ?? derived;
  if (!Number.isInteger(rconPort) || rconPort < 1 || rconPort > 65535) return { ok: false, error: "invalid_port" };

  return {
    ok: true,
    value: {
      address: gamePort === DEFAULT_GAME_PORT ? host : `${host}:${gamePort}`,
      host,
      gamePort,
      rconHost: host,
      rconPort,
    },
  };
}

export const DEFAULT_BOT = "AIBrain";

/** Task text for `aibrain task` (server rejects quotes/newlines, max 500). */
export function cleanTask(input: string): string {
  return input.replace(/["\r\n]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 500);
}
