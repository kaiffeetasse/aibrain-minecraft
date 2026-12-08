import net from "node:net";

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

export type RconTarget = { host: string; port: number; password: string };

/**
 * RCON against an arbitrary server (the session form connects to the player's
 * own host). The legacy `rcon()` keeps using the env-configured server.
 */
export async function rconWith(target: RconTarget, command: string, timeoutMs = 5000): Promise<string> {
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

    const finish = (error?: Error) => {
      if (settled) return;
      settled = true;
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
          setTimeout(() => finish(), 60);
        }
      }
    });
  });
}

export async function rcon(command: string, timeoutMs = 5000): Promise<string> {
  if (!PASSWORD) {
    throw new Error("RCON password not configured");
  }
  return new Promise<string>((resolve, reject) => {
    const socket = net.createConnection({ host: HOST, port: PORT });
    let buffer = Buffer.alloc(0);
    let authenticated = false;
    let answer = "";
    let settled = false;

    const finish = (error?: Error) => {
      if (settled) return;
      settled = true;
      socket.destroy();
      if (error) reject(error);
      else resolve(answer.trim());
    };

    socket.setTimeout(timeoutMs, () => finish(new Error("RCON timeout")));
    socket.on("error", (error) => finish(error));
    socket.on("connect", () => socket.write(encode(1, TYPE_AUTH, PASSWORD)));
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
          // Give the server one more tick to send a trailing empty packet.
          setTimeout(() => finish(), 60);
        }
      }
    });
  });
}
