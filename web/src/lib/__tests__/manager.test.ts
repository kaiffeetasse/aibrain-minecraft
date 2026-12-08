import { afterEach, describe, expect, it, vi } from "vitest";

import { ManagerError, ManagerError as ManagerErrorType, managerFetch } from "../manager";

const OLD = { url: process.env.AIBRAIN_MANAGER_URL, token: process.env.AIBRAIN_MANAGER_TOKEN };

afterEach(() => {
  if (OLD.url === undefined) delete process.env.AIBRAIN_MANAGER_URL;
  else process.env.AIBRAIN_MANAGER_URL = OLD.url;
  if (OLD.token === undefined) delete process.env.AIBRAIN_MANAGER_TOKEN;
  else process.env.AIBRAIN_MANAGER_TOKEN = OLD.token;
});

function fakeResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
}

describe("managerFetch", () => {
  it("fails closed without a token", async () => {
    delete process.env.AIBRAIN_MANAGER_TOKEN;
    const fetchImpl = vi.fn();
    await expect(managerFetch("/clients", {}, fetchImpl)).rejects.toMatchObject({ code: "manager_not_configured", status: 503 });
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("sends the bearer token and forwards the body", async () => {
    process.env.AIBRAIN_MANAGER_URL = "http://manager:18790/";
    process.env.AIBRAIN_MANAGER_TOKEN = "secret";
    const fetchImpl = vi.fn(async () => fakeResponse({ clients: [] }));
    await managerFetch("/clients", { method: "POST", body: JSON.stringify({ a: 1 }) }, fetchImpl);
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://manager:18790/clients");
    expect((init.headers as Record<string, string>).authorization).toBe("Bearer secret");
    expect((init.headers as Record<string, string>)["content-type"]).toBe("application/json");
  });

  it("keeps manager error codes and status", async () => {
    process.env.AIBRAIN_MANAGER_TOKEN = "secret";
    const fetchImpl = async () => fakeResponse({ error: "pool_full" }, 409);
    await expect(managerFetch("/clients", {}, fetchImpl)).rejects.toMatchObject({ code: "pool_full", status: 409 });
  });

  it("turns a network error into manager_unreachable", async () => {
    process.env.AIBRAIN_MANAGER_TOKEN = "secret";
    const fetchImpl = async () => {
      throw new Error("connect ECONNREFUSED");
    };
    const error = await managerFetch("/clients", {}, fetchImpl).catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ManagerErrorType);
    expect((error as ManagerError).code).toBe("manager_unreachable");
  });
});
