import { connection } from "next/server";

import { billingStatus } from "@/lib/billing";
import { guardRead } from "@/lib/guard";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function accountId(request: Request): string {
  return (request.headers.get("x-aibrain-account") ?? "local").trim() || "local";
}

/** Billing state + product table for `/preise` (BIZ-3). */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/billing/status", "billing.read");
  if (denied) return denied;
  await connection();
  try {
    return noStore({ ok: true, billing: billingStatus(accountId(request)) });
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
}
