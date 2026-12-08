import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { requireAuth, resetAuthFailures } from "../auth";

function request(headers: Record<string, string> = {}): Request {
  return new Request("http://localhost/api/session", { headers });
}

describe("requireAuth (WEB-2 token gate)", () => {
  const original = process.env.AIBRAIN_WEB_TOKEN;

  beforeEach(() => {
    resetAuthFailures();
    process.env.AIBRAIN_WEB_TOKEN = "s3cret-token";
  });

  afterEach(() => {
    if (original === undefined) delete process.env.AIBRAIN_WEB_TOKEN;
    else process.env.AIBRAIN_WEB_TOKEN = original;
    resetAuthFailures();
  });

  it("fails closed with 503 when the server has no token", async () => {
    delete process.env.AIBRAIN_WEB_TOKEN;
    const response = requireAuth(request());
    expect(response?.status).toBe(503);
    expect((await response!.json()).error).toBe("web_token_not_configured");
  });

  it("treats an empty token as unconfigured (no accidental open console)", () => {
    process.env.AIBRAIN_WEB_TOKEN = "   ";
    expect(requireAuth(request())?.status).toBe(503);
  });

  it("rejects a missing token with 401", async () => {
    const response = requireAuth(request());
    expect(response?.status).toBe(401);
    expect((await response!.json()).error).toBe("unauthorized");
  });

  it("rejects a wrong token of any length without throwing", () => {
    expect(requireAuth(request({ "x-aibrain-token": "short" }))?.status).toBe(401);
    expect(requireAuth(request({ "x-aibrain-token": "s3cret-token-but-longer" }))?.status).toBe(401);
    expect(requireAuth(request({ "x-aibrain-token": "s3cret-tokeX" }))?.status).toBe(401);
  });

  it("accepts the header token and the Bearer form", () => {
    expect(requireAuth(request({ "x-aibrain-token": "s3cret-token" }))).toBeNull();
    expect(requireAuth(request({ authorization: "Bearer s3cret-token" }))).toBeNull();
  });

  it("blocks brute force with 429 after 20 failures", async () => {
    for (let attempt = 0; attempt < 20; attempt += 1) {
      expect(requireAuth(request({ "x-aibrain-token": `wrong-${attempt}`, "x-forwarded-for": "203.0.113.7" }))?.status).toBe(401);
    }
    const blocked = requireAuth(request({ "x-aibrain-token": "s3cret-token", "x-forwarded-for": "203.0.113.7" }));
    expect(blocked?.status).toBe(429);
    expect((await blocked!.json()).error).toBe("too_many_auth_failures");
    expect(blocked?.headers.get("retry-after")).toMatch(/^\d+$/);
    // another client is not affected
    expect(requireAuth(request({ "x-aibrain-token": "s3cret-token", "x-forwarded-for": "198.51.100.9" }))).toBeNull();
  });
});
