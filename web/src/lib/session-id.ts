/**
 * WEB-5: the browser identifies its console session with a random httpOnly
 * cookie. The id is opaque; the RCON password stays in the server's memory.
 */
export const SESSION_COOKIE = "bm_sid";

export function sessionIdFrom(request: Request): string | null {
  const header = request.headers.get("cookie") ?? "";
  for (const part of header.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name === SESSION_COOKIE) {
      const value = rest.join("=").trim();
      return /^[0-9a-f-]{36}$/i.test(value) ? value : null;
    }
  }
  return null;
}

/**
 * `Secure` only when the browser reached us over TLS (directly or via proxy),
 * otherwise the cookie would be dropped on the plain-HTTP LAN demo.
 */
export function sessionCookie(id: string, request: Request, maxAgeSeconds = 2 * 60 * 60): string {
  const proto = (request.headers.get("x-forwarded-proto") ?? "").split(",")[0].trim().toLowerCase();
  const secure = proto === "https" || new URL(request.url).protocol === "https:";
  const parts = [
    `${SESSION_COOKIE}=${id}`,
    "Path=/",
    "HttpOnly",
    "SameSite=Lax",
    `Max-Age=${maxAgeSeconds}`,
  ];
  if (secure) parts.push("Secure");
  return parts.join("; ");
}

/** Expire the cookie (logout / DELETE). */
export function clearedCookie(request: Request): string {
  return `${sessionCookie("", request, 0)}`;
}
