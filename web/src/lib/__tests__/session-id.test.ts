import { describe, expect, it } from "vitest";

import { SESSION_COOKIE, clearedCookie, sessionCookie, sessionIdFrom } from "../session-id";

const ID = "11111111-1111-4111-8111-111111111111";

function request(headers: Record<string, string> = {}, url = "http://127.0.0.1:3101/api/session") {
  return new Request(url, { headers });
}

describe("session cookie", () => {
  it("reads its own cookie out of a header with several cookies", () => {
    expect(sessionIdFrom(request({ cookie: `theme=dark; ${SESSION_COOKIE}=${ID}; other=1` }))).toBe(ID);
  });

  it("ignores missing, empty and malformed ids", () => {
    expect(sessionIdFrom(request())).toBeNull();
    expect(sessionIdFrom(request({ cookie: `${SESSION_COOKIE}=` }))).toBeNull();
    expect(sessionIdFrom(request({ cookie: `${SESSION_COOKIE}=not-a-uuid"` }))).toBeNull();
    expect(sessionIdFrom(request({ cookie: `__Host-${SESSION_COOKIE}=${ID}` }))).toBeNull();
  });

  it("is httpOnly, same-site and not Secure on plain HTTP (LAN demo)", () => {
    const cookie = sessionCookie(ID, request());
    expect(cookie).toContain(`${SESSION_COOKIE}=${ID}`);
    expect(cookie).toContain("HttpOnly");
    expect(cookie).toContain("SameSite=Lax");
    expect(cookie).not.toContain("Secure");
  });

  it("adds Secure behind a TLS proxy", () => {
    expect(sessionCookie(ID, request({ "x-forwarded-proto": "https" }))).toContain("Secure");
    expect(sessionCookie(ID, request({}, "https://aibrain.kai.gg/api/session"))).toContain("Secure");
  });

  it("expires the cookie on logout", () => {
    expect(clearedCookie(request())).toContain("Max-Age=0");
  });
});
