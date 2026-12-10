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

describe("WEB-5 roles, cookie session and origin", () => {
  const env = { ...process.env };
  const req = (headers: Record<string, string> = {}, method = "POST") =>
    new Request("http://localhost/api/command", { method, headers });

  beforeEach(() => {
    resetAuthFailures();
    process.env.AIBRAIN_WEB_TOKEN = "operator-token";
    process.env.AIBRAIN_WEB_VIEW_TOKEN = "viewer-token";
    process.env.AIBRAIN_SESSION_SECRET = "0123456789abcdef0123456789abcdef";
    delete process.env.AIBRAIN_WEB_ORIGIN;
  });

  afterEach(() => {
    process.env = { ...env };
    resetAuthFailures();
  });

  it("maps each token to its role and rejects unknown ones", async () => {
    const { roleForToken } = await import("../auth");
    expect(roleForToken("operator-token")).toBe("operator");
    expect(roleForToken("viewer-token")).toBe("viewer");
    expect(roleForToken("viewer-token ")).toBe("viewer");
    expect(roleForToken("nope")).toBeNull();
    expect(roleForToken("")).toBeNull();
  });

  it("issues a signed cookie that verifies, expires and resists tampering", async () => {
    const { issueSession, verifySession, SESSION_TTL_SECONDS } = await import("../auth");
    const value = issueSession("viewer", 60, 1_000_000)!;
    expect(value).toMatch(/^v1\.viewer\.\d+\.[A-Za-z0-9_-]+$/);
    expect(verifySession(value, 1_000_000)).toBe("viewer");
    expect(verifySession(value, 1_000_000 + 61_000)).toBeNull();
    // flip one character of the MAC
    const tampered = value.slice(0, -1) + (value.endsWith("A") ? "B" : "A");
    expect(verifySession(tampered, 1_000_000)).toBeNull();
    // role swap without a new MAC
    expect(verifySession(value.replace("viewer", "operator"), 1_000_000)).toBeNull();
    expect(issueSession("operator", SESSION_TTL_SECONDS, 0)).toMatch(/^v1\.operator\./);
  });

  it("refuses to issue a cookie without a session secret", async () => {
    delete process.env.AIBRAIN_SESSION_SECRET;
    const { issueSession, verifySession } = await import("../auth");
    expect(issueSession("operator")).toBeNull();
    expect(verifySession("v1.operator.9999999999.abc")).toBeNull();
  });

  it("authenticates a viewer by cookie but forbids operator routes", async () => {
    const { issueSession, authFailure } = await import("../auth");
    const cookie = `aibrain_session=${issueSession("viewer")!}`;
    expect(authFailure(req({ cookie }), "viewer")).toBeNull();
    const denied = authFailure(req({ cookie }), "operator");
    expect(denied?.status).toBe(403);
    expect((await denied!.json()).error).toBe("forbidden");
    expect(authFailure(req({ cookie: "aibrain_session=garbage" }), "viewer")?.status).toBe(401);
  });

  it("accepts only same-origin or configured origins for cookie writes", async () => {
    const { originAllowed } = await import("../guard");
    expect(originAllowed(req({ origin: "http://localhost" }))).toBe(true);
    expect(originAllowed(req({ origin: "https://evil.example" }))).toBe(false);
    expect(originAllowed(req({ "x-aibrain-token": "x" }))).toBe(true); // no Origin at all
    process.env.AIBRAIN_WEB_ORIGIN = "https://aibrain.kai.gg,https://play.kai.gg";
    expect(originAllowed(req({ origin: "https://aibrain.kai.gg" }))).toBe(true);
    expect(originAllowed(req({ origin: "https://evil.example" }))).toBe(false);
  });

  it("blocks a cookie write from a foreign origin with 403 bad_origin before the handler", async () => {
    const { issueSession } = await import("../auth");
    const { guard } = await import("../guard");
    const cookie = `aibrain_session=${issueSession("operator")!}`;
    const denied = guard(req({ cookie, origin: "https://evil.example" }), "command", {
      route: "/api/command",
      action: "command",
      audit: true,
    });
    expect(denied?.status).toBe(403);
    expect((await denied!.json()).error).toBe("bad_origin");
    // GET is safe and stays allowed
    const read = guard(req({ cookie, origin: "https://evil.example" }, "GET"), "read", { route: "/api/status", action: "status" }, "viewer");
    expect(read).toBeNull();
    // header auth is immune: the browser cannot attach that header cross-site
    const header = guard(req({ "x-aibrain-token": "operator-token", origin: "https://evil.example" }), "command", { route: "/api/command", action: "command" });
    expect(header).toBeNull();
  });
});

describe("identityProbe (WEB-8: first visit is not an error)", () => {
  const originalToken = process.env.AIBRAIN_WEB_TOKEN;
  const originalSecret = process.env.AIBRAIN_SESSION_SECRET;

  afterEach(() => {
    if (originalToken === undefined) delete process.env.AIBRAIN_WEB_TOKEN;
    else process.env.AIBRAIN_WEB_TOKEN = originalToken;
    if (originalSecret === undefined) delete process.env.AIBRAIN_SESSION_SECRET;
    else process.env.AIBRAIN_SESSION_SECRET = originalSecret;
  });

  it("reports an anonymous caller as signed out instead of failing", async () => {
    const { identityProbe } = await import("../auth");
    process.env.AIBRAIN_WEB_TOKEN = "s3cret-token";
    const me = identityProbe(request());
    expect(me).toEqual({ signedIn: false, role: null, configured: true });
  });

  it("separates 'no token configured' from 'not signed in'", async () => {
    const { identityProbe } = await import("../auth");
    delete process.env.AIBRAIN_WEB_TOKEN;
    expect(identityProbe(request()).configured).toBe(false);
  });

  it("names the role for a header token and for a valid cookie", async () => {
    const { identityProbe, issueSession } = await import("../auth");
    process.env.AIBRAIN_WEB_TOKEN = "s3cret-token";
    process.env.AIBRAIN_SESSION_SECRET = "test-secret";
    expect(identityProbe(request({ "x-aibrain-token": "s3cret-token" }))).toEqual({
      signedIn: true,
      role: "operator",
      configured: true,
    });
    const cookie = `aibrain_session=${issueSession("operator")!}`;
    expect(identityProbe(request({ cookie }))).toMatchObject({ signedIn: true, role: "operator" });
    // a forged/garbage cookie stays signed out
    expect(identityProbe(request({ cookie: "aibrain_session=garbage" })).signedIn).toBe(false);
  });
});
