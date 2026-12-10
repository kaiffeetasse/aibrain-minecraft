import { connection } from "next/server";

import { getAccount } from "@/lib/accounts";
import { identityProbe } from "@/lib/auth";
import { throttle } from "@/lib/guard";
import { quotaState } from "@/lib/quota";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function accountId(request: Request): string {
  return (request.headers.get("x-aibrain-account") ?? "local").trim() || "local";
}

/**
 * Plan badge + watermark data for the console (BIZ-1).
 *
 * WEB-8: an anonymous visitor has no account, so the honest answer is "no
 * quota yet" (200, quota null) — not a 401 on page load. A signed-in caller
 * still gets the real counter of their account.
 */
export async function GET(request: Request) {
  const limited = throttle(request, "read", { route: "/api/quota", action: "quota.read" });
  if (limited) return limited;
  const me = identityProbe(request);
  if (!me.signedIn) return noStore({ ok: true, signedIn: false, quota: null });
  await connection();
  try {
    return noStore({ ok: true, signedIn: true, quota: quotaState(getAccount(accountId(request))) });
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
}
