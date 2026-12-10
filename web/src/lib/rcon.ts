import { createHash } from "node:crypto";
import net from "node:net";

import { rconQueue } from "./rcon-lock";

/**
 * Minimal RCON client (Source RCON protocol) used by the console to talk to
 * the Minecraft server. One short-lived connection per command keeps the
 * server-side implementation simple and avoids stale sockets after a restart.
 */

const HOST = process.env.AIBRAIN_RCON_HOST ?? "127.0.0.1";
const PORT = Number(process.env.AIBRAIN_RCON_PORT ?? 25575);
const PASSWORD = process.env.AIBRAIN_RCON_PASSWORD ?? "";

const TYPE_AUTH = 3;
const TYPE_AUTH_RESPONSE = 2;
const TYPE_COMMAND = 2;
const TYPE_RESPONSE = 0;

/** Auth id for batched calls; command ids are 1..n so answers stay separable. */
const AUTH_ID = 0x7ffffff0;

function encode(id: number, type: number, body: string): Buffer {
  const payload = Buffer.concat([Buffer.from(body, "utf8"), Buffer.from([0, 0])]);
  const packet = Buffer.alloc(12 + payload.length);
  packet.writeInt32LE(packet.length - 4, 0);
  packet.writeInt32LE(id, 4);
  packet.writeInt32LE(type, 8);
  payload.copy(packet, 12);
  return packet;
}

type Packet = { id: number; type: number; body: string };

function readPackets(buffer: Buffer): { packets: Packet[]; rest: Buffer } {
  const packets: Packet[] = [];
  let offset = 0;
  while (buffer.length - offset >= 12) {
    const length = buffer.readInt32LE(offset);
    if (buffer.length - offset - 4 < length) break;
    const id = buffer.readInt32LE(offset + 4);
    const type = buffer.readInt32LE(offset + 8);
    const body = buffer.subarray(offset + 12, offset + 4 + length - 2).toString("utf8");
    packets.push({ id, type, body });
    offset += 4 + length;
  }
  return { packets, rest: buffer.subarray(offset) };
}

export function rconConfig() {
  return { host: HOST, port: PORT, configured: PASSWORD.length > 0 };
}

/**
 * The env-configured server as an explicit target. WEB-3 3c reads history and
 * queue for the classic console (env target + token) just like for a WEB-8
 * session — both paths end in the same `rconWith`.
 */
export function envTarget(): RconTarget | null {
  if (PASSWORD) return { host: HOST, port: PORT, password: PASSWORD };
  // The console also runs without AIBRAIN_RCON_* — the entry page then uses
  // the default server (AIBRAIN_DEFAULT_RCON_*, e.g. the LAN box). Read-only
  // views follow that same default instead of showing "not configured".
  const host = (process.env.AIBRAIN_DEFAULT_RCON_HOST ?? "").trim();
  const portRaw = (process.env.AIBRAIN_DEFAULT_RCON_PORT ?? "").trim();
  const password = (process.env.AIBRAIN_DEFAULT_RCON_PASSWORD ?? "").trim();
  const port = Number(portRaw || 25575);
  if (!host || !password || !Number.isFinite(port)) return null;
  return { host, port, password };
}

export type RconTarget = { host: string; port: number; password: string };

/** Stable key for one server: same host/port/password share one queue. */
export function targetKey(target: RconTarget): string {
  const secret = createHash("sha256").update(target.password).digest("hex").slice(0, 12);
  return `${target.host}:${target.port}:${secret}`;
}

/**
 * One RCON command over its own socket. Callers go through the per-target
 * queue below (UX-7): two sockets at once make vanilla RCON answer the wrong
 * client or not at all.
 */
function rconOnce(target: RconTarget, command: string, timeoutMs: number): Promise<string> {
  const { host, port, password } = target;
  if (!password) {
    throw new Error("RCON password missing");
  }
  return new Promise<string>((resolve, reject) => {
    const socket = net.createConnection({ host, port });
    let buffer = Buffer.alloc(0);
    let authenticated = false;
    let answer = "";
    let settled = false;
    let quiet: ReturnType<typeof setTimeout> | null = null;

    const finish = (error?: Error) => {
      if (settled) return;
      settled = true;
      if (quiet) clearTimeout(quiet);
      socket.destroy();
      if (error) reject(error);
      else resolve(answer.trim());
    };

    socket.setTimeout(timeoutMs, () => finish(new Error("RCON timeout")));
    socket.on("error", (error) => finish(error));
    socket.on("connect", () => socket.write(encode(1, TYPE_AUTH, password)));
    socket.on("data", (chunk) => {
      buffer = Buffer.concat([buffer, chunk]);
      const { packets, rest } = readPackets(buffer);
      buffer = Buffer.from(rest);
      for (const packet of packets) {
        if (!authenticated) {
          if (packet.id === -1) {
            finish(new Error("RCON authentication failed"));
            return;
          }
          if (packet.type === TYPE_AUTH_RESPONSE || packet.id === 1) {
            authenticated = true;
            socket.write(encode(2, TYPE_COMMAND, command));
          }
          continue;
        }
        if (packet.type === TYPE_RESPONSE) {
          answer += packet.body;
          // Vanilla splits only at 4096-10 bytes; a shorter packet ends the answer.
          if (packet.body.length >= 4000) {
            if (quiet) clearTimeout(quiet);
            quiet = setTimeout(() => finish(), 60);
            quiet.unref?.();
          } else {
            finish();
          }
        }
      }
    });
  });
}

/**
 * RCON against an arbitrary server (the session form connects to the player's
 * own host). The legacy `rcon()` keeps using the env-configured server.
 */
export async function rconWith(target: RconTarget, command: string, timeoutMs = 5000): Promise<string> {
  return rconQueue(targetKey(target), () => rconOnce(target, command, timeoutMs), { waitMs: timeoutMs });
}

/**
 * Several commands over **one** authenticated socket (UX-7). The console's
 * snapshot used to open seven sockets per poll; with ten tabs that starved the
 * game server's answer queue and produced 502s. This sends the commands one
 * after the other (vanilla RCON drops a connection that gets several at once)
 * but pays the TCP handshake and auth only once.
 */
export async function rconBatch(target: RconTarget, commands: string[], timeoutMs = 5000): Promise<string[]> {
  if (commands.length === 0) return [];
  if (!target.password) throw new Error("RCON password missing");
  return rconQueue(
    targetKey(target),
    () =>
      new Promise<string[]>((resolve, reject) => {
        const { host, port, password } = target;
        const socket = net.createConnection({ host, port });
        const answers = commands.map(() => "");
        const seen = new Set<number>();
        let buffer = Buffer.alloc(0);
        let authenticated = false;
        let settled = false;
        let next = 0;
        let timer: ReturnType<typeof setTimeout> | null = null;

        const finish = (error?: Error) => {
          if (settled) return;
          settled = true;
          if (timer) clearTimeout(timer);
          socket.destroy();
          if (error) reject(error);
          else resolve(answers.map((answer) => answer.trim()));
        };

        const sendNext = () => {
          if (next >= commands.length) return;
          const index = next;
          next += 1;
          socket.write(encode(index + 1, TYPE_COMMAND, commands[index]));
        };

        /** Vanilla splits an answer at 4096-10 bytes; a shorter packet is the end. */
        const LONG_ANSWER = 4000;

        const advance = (delay = 0) => {
          if (timer) clearTimeout(timer);
          timer = setTimeout(
            () => {
              timer = null;
              if (settled) return;
              if (next < commands.length) sendNext();
              else finish();
            },
            delay,
          );
          timer.unref?.();
        };

        socket.setTimeout(timeoutMs, () => finish(new Error("RCON timeout")));
        socket.on("error", (error) => finish(error));
        socket.on("connect", () => socket.write(encode(AUTH_ID, TYPE_AUTH, password)));
        socket.on("data", (chunk) => {
          buffer = Buffer.concat([buffer, chunk]);
          const { packets, rest } = readPackets(buffer);
          buffer = Buffer.from(rest);
          for (const packet of packets) {
            if (!authenticated) {
              if (packet.id === -1) {
                finish(new Error("RCON authentication failed"));
                return;
              }
              if (packet.type === TYPE_AUTH_RESPONSE) {
                authenticated = true;
                sendNext();
              }
              continue;
            }
            if (packet.type !== TYPE_RESPONSE || packet.id < 1 || packet.id > commands.length) continue;
            answers[packet.id - 1] += packet.body;
            if (packet.body.length >= LONG_ANSWER) {
              // Long answer: wait for the remaining fragments (Nagle/delayed ACK).
              advance(60);
              continue;
            }
            seen.add(packet.id);
            if (packet.id === next) {
              // Short answer = complete: the next command goes out at once.
              if (next >= commands.length) advance(60);
              else advance();
            } else if (next >= commands.length) {
              // A late fragment of the last answer just extends the window.
              advance(60);
            }
          }
        });
      }),
    { waitMs: timeoutMs },
  );
}

export async function rcon(command: string, timeoutMs = 5000): Promise<string> {
  const target = envTarget();
  if (!target) {
    throw new Error("RCON password not configured");
  }
  return rconWith(target, command, timeoutMs);
}
