/**
 * WEB-5 AC3/AC9: a browser trades the access code for an HttpOnly cookie once.
 * No token ever lands in localStorage/sessionStorage, so an injected script
 * cannot read it, and a reload stays signed in for 12 hours.
 */

export type LoginResult = { ok: true } | { ok: false; status: number; error?: string; detail?: string };

export async function loginWithToken(token: string): Promise<LoginResult> {
  const value = token.trim();
  if (!value) return { ok: false, status: 400, error: "empty_token" };
  try {
    const response = await fetch("/api/session", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ action: "login", token: value }),
      cache: "no-store",
    });
    if (response.status === 204) return { ok: true };
    const data = (await response.json().catch(() => ({}))) as { error?: string; detail?: string };
    return { ok: false, status: response.status, error: data.error, detail: data.detail };
  } catch (error) {
    return { ok: false, status: 0, error: error instanceof Error ? error.message : String(error) };
  }
}

export async function logoutSession(): Promise<void> {
  await fetch("/api/session", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ action: "logout" }),
    cache: "no-store",
  }).catch(() => undefined);
}
