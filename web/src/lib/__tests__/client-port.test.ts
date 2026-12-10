import { createServer, type Server } from "node:net";
import { afterEach, describe, expect, it } from "vitest";

import { pickFreePort, portFree } from "../client-port";

/**
 * Known Issue 31: der Dienst-Client hält 18799. Ein Spawn für einen anderen
 * Server muss einen freien Nachbarport bekommen — zwei Starts hintereinander
 * dürfen nie denselben Port nehmen.
 */
const BASE = 19100;
const servers: Server[] = [];

function hold(port: number): Promise<Server> {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.once("error", reject);
    server.listen(port, "127.0.0.1", () => {
      servers.push(server);
      resolve(server);
    });
  });
}

function release(server: Server): Promise<void> {
  return new Promise((resolve) => server.close(() => resolve()));
}

afterEach(async () => {
  while (servers.length > 0) await release(servers.pop() as Server);
});

describe("portFree", () => {
  it("erkennt einen belegten Port", async () => {
    await hold(BASE);
    expect(await portFree(BASE)).toBe(false);
  });

  it("meldet einen freien Port als frei", async () => {
    expect(await portFree(BASE + 7)).toBe(true);
  });
});

describe("pickFreePort", () => {
  it("überspringt den belegten Dienst-Port und nimmt den nächsten freien", async () => {
    await hold(BASE);
    expect(await pickFreePort(BASE)).toBe(BASE + 1);
  });

  it("nimmt nach zwei belegten Ports den dritten — zwei Starts kollidieren nicht", async () => {
    await hold(BASE);
    await hold(BASE + 1);
    const port = await pickFreePort(BASE);
    expect(port).toBe(BASE + 2);
    // der erste Spawn hält BASE+2 jetzt selbst: der nächste Start weicht aus
    const next = createServer();
    await new Promise<void>((resolve) => next.listen(port, "127.0.0.1", resolve));
    servers.push(next);
    expect(await pickFreePort(BASE)).toBe(BASE + 3);
  });

  it("wirft, wenn alle Ports belegt sind", async () => {
    await hold(BASE);
    await hold(BASE + 1);
    await expect(pickFreePort(BASE, 1)).rejects.toThrow(/kein freier Client-Port/);
  });
});
