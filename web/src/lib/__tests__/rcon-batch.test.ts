import net from "node:net";

import { afterEach, describe, expect, it } from "vitest";

import { clearQueues } from "../rcon-lock";
import { rconBatch, rconWith } from "../rcon";

/** Minimal Source-RCON server: auth, then one text answer per command id. */
function fakeRcon(options: { split?: boolean } = {}) {
  let connections = 0;
  let busy = 0;
  let peakBusy = 0;
  const sockets = new Set<net.Socket>();
  const server = net.createServer((socket) => {
    connections += 1;
    sockets.add(socket);
    socket.on("close", () => sockets.delete(socket));
    let buffer = Buffer.alloc(0);
    socket.on("data", (chunk) => {
      buffer = Buffer.concat([buffer, chunk]);
      while (buffer.length >= 12) {
        const length = buffer.readInt32LE(0);
        if (buffer.length - 4 < length) break;
        const id = buffer.readInt32LE(4);
        const type = buffer.readInt32LE(8);
        const body = buffer.subarray(12, 4 + length - 2).toString("utf8");
        buffer = buffer.subarray(4 + length);
        const reply = (rid: number, rtype: number, text: string) => {
          const payload = Buffer.from(`${text}\u0000\u0000`, "utf8");
          const packet = Buffer.alloc(12 + payload.length);
          packet.writeInt32LE(packet.length - 4, 0);
          packet.writeInt32LE(rid, 4);
          packet.writeInt32LE(rtype, 8);
          payload.copy(packet, 12);
          if (process.env.RCON_DEBUG) console.error("[fake] write", rid, rtype, JSON.stringify(text), packet.length, packet.subarray(0, 12).toString("hex"));
          socket.write(packet);
        };
        if (type === 3) {
          // Auth: same id, type 2, empty body.
          reply(id, 2, "");
          continue;
        }
        const answer = `echo:${body}`;
        // Hold the command "executing" for a moment: two clients that answer
        // at once are exactly the case vanilla RCON gets wrong.
        busy += 1;
        peakBusy = Math.max(peakBusy, busy);
        setTimeout(() => {
          if (options.split && answer.length > 4) {
            reply(id, 0, answer.slice(0, 4));
            reply(id, 0, answer.slice(4));
          } else {
            reply(id, 0, answer);
          }
          busy -= 1;
        }, 10);
      }
    });
  });
  return {
    server,
    connections: () => connections,
    peakBusy: () => peakBusy,
    close: () =>
      new Promise<void>((resolve) => {
        for (const socket of sockets) socket.destroy();
        server.close(() => resolve());
      }),
  };
}

const listen = (server: net.Server) =>
  new Promise<number>((resolve) => server.listen(0, "127.0.0.1", () => resolve((server.address() as net.AddressInfo).port)));

afterEach(() => clearQueues());

describe("rconBatch", () => {
  it("runs several commands over one connection and keeps the answers apart", async () => {
    const fake = fakeRcon();
    const port = await listen(fake.server);
    const answers = await rconBatch({ host: "127.0.0.1", port, password: "pw" }, ["list", "aibrain status", "aibrain live"]);
    expect(answers).toEqual(["echo:list", "echo:aibrain status", "echo:aibrain live"]);
    expect(fake.connections()).toBe(1);
    await fake.close();
  });

  it("reassembles an answer that arrives in two packets", async () => {
    const fake = fakeRcon({ split: true });
    const port = await listen(fake.server);
    const [answer] = await rconBatch({ host: "127.0.0.1", port, password: "pw" }, ["abcdefgh"]);
    expect(answer).toBe("echo:abcdefgh");
    await fake.close();
  });

  it("never opens two sockets at once — parallel callers are queued", async () => {
    const fake = fakeRcon();
    const port = await listen(fake.server);
    const target = { host: "127.0.0.1", port, password: "pw" };
    const results = await Promise.all(Array.from({ length: 6 }, () => rconWith(target, "list")));
    expect(results).toEqual(Array.from({ length: 6 }, () => "echo:list"));
    // Six commands, six short-lived sockets — but never two commands at once.
    expect(fake.peakBusy()).toBe(1);
    await fake.close();
  });

  it("reports a timeout instead of hanging when the server stays silent", async () => {
    const sockets = new Set<net.Socket>();
    const server = net.createServer((socket) => {
      sockets.add(socket);
    });
    const port = await listen(server);
    await expect(rconBatch({ host: "127.0.0.1", port, password: "pw" }, ["list"], 120)).rejects.toThrow(/timeout/i);
    for (const socket of sockets) socket.destroy();
    await new Promise<void>((resolve) => server.close(() => resolve()));
  });
});
