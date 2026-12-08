import net from "node:net";

/**
 * Minecraft Server List Ping (status protocol) for the one-field entry (WEB-8).
 *
 * The entry page pings the address while the user types the first task, so a
 * wrong address is visible before anything is started. This is the plain
 * vanilla handshake + status request; a vanilla or modded server answers with
 * version, MOTD and player counts. No play session, no login.
 */

export type ServerStatus =
  | {
      online: true;
      version: string | null;
      players: { online: number; max: number } | null;
      motd: string | null;
    }
  | { online: false; reason: "timeout" | "refused" | "protocol" };

export function encodeVarint(value: number): Buffer {
  const bytes: number[] = [];
  let rest = value >>> 0;
  do {
    let byte = rest & 0x7f;
    rest >>>= 7;
    if (rest !== 0) byte |= 0x80;
    bytes.push(byte);
  } while (rest !== 0);
  return Buffer.from(bytes);
}

export function decodeVarint(buffer: Buffer, offset = 0): { value: number; size: number } | null {
  let value = 0;
  let size = 0;
  for (let index = offset; index < buffer.length; index += 1) {
    const byte = buffer[index];
    value |= (byte & 0x7f) << (7 * size);
    size += 1;
    if ((byte & 0x80) === 0) return { value: value >>> 0, size };
    if (size > 5) return null;
  }
  return null;
}

function frame(parts: Buffer[]): Buffer {
  const payload = Buffer.concat(parts);
  return Buffer.concat([encodeVarint(payload.length), payload]);
}

/** Handshake (next state = status) followed by the status request. */
export function statusRequest(host: string, port: number, protocol = 0): Buffer {
  const name = Buffer.from(host, "utf8");
  const handshake = frame([
    encodeVarint(0x00),
    encodeVarint(protocol),
    encodeVarint(name.length),
    name,
    Buffer.from([(port >> 8) & 0xff, port & 0xff]),
    encodeVarint(1),
  ]);
  return Buffer.concat([handshake, frame([encodeVarint(0x00)])]);
}

/** One length-prefixed packet; `null` when the buffer holds no complete packet. */
export function readPacket(buffer: Buffer): { id: number; payload: Buffer; rest: Buffer } | null {
  const length = decodeVarint(buffer, 0);
  if (!length) return null;
  const end = length.size + length.value;
  if (buffer.length < end) return null;
  const body = buffer.subarray(length.size, end);
  const id = decodeVarint(body, 0);
  if (!id) return null;
  return { id: id.value, payload: body.subarray(id.size), rest: buffer.subarray(end) };
}

/** `description` is a string or a chat component; flatten it for the UI. */
export function motdOf(description: unknown): string | null {
  if (typeof description === "string") return description;
  if (description && typeof description === "object") {
    const node = description as { text?: unknown; extra?: unknown };
    const head = typeof node.text === "string" ? node.text : "";
    const extra = Array.isArray(node.extra) ? node.extra.map((part) => motdOf(part) ?? "").join("") : "";
    const text = `${head}${extra}`.trim();
    return text || null;
  }
  return null;
}

export function parseStatus(text: string): ServerStatus {
  const data = JSON.parse(text) as {
    version?: { name?: unknown };
    players?: { online?: unknown; max?: unknown };
    description?: unknown;
  };
  return {
    online: true,
    version: typeof data.version?.name === "string" ? data.version.name : null,
    players:
      typeof data.players?.online === "number" && typeof data.players?.max === "number"
        ? { online: data.players.online, max: data.players.max }
        : null,
    motd: motdOf(data.description),
  };
}

export function pingServer(host: string, port: number, timeoutMs = 3000): Promise<ServerStatus> {
  return new Promise((resolve) => {
    let settled = false;
    const finish = (status: ServerStatus) => {
      if (settled) return;
      settled = true;
      socket.destroy();
      resolve(status);
    };

    const socket = net.createConnection({ host, port });
    socket.setTimeout(timeoutMs, () => finish({ online: false, reason: "timeout" }));
    socket.on("error", (error: NodeJS.ErrnoException) =>
      finish({ online: false, reason: error.code === "ECONNREFUSED" ? "refused" : "refused" }),
    );
    socket.on("connect", () => socket.write(statusRequest(host, port)));

    let buffer = Buffer.alloc(0);
    socket.on("data", (chunk) => {
      buffer = Buffer.concat([buffer, chunk]);
      const packet = readPacket(buffer);
      if (!packet) return;
      if (packet.id !== 0x00) return finish({ online: false, reason: "protocol" });
      const length = decodeVarint(packet.payload, 0);
      if (!length || packet.payload.length < length.size + length.value) return;
      const json = packet.payload.subarray(length.size, length.size + length.value).toString("utf8");
      try {
        finish(parseStatus(json));
      } catch {
        finish({ online: false, reason: "protocol" });
      }
    });
  });
}
