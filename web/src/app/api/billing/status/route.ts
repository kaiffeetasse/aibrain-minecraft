import { connection } from "next/server";

import { billingMode, billingStatus, productCatalog } from "@/lib/billing";
import { throttle } from "@/lib/guard";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function accountId(request: Request): string {
  return (request.headers.get("x-aibrain-account") ?? "local").trim() || "local";
}

/**
 * Billing state + product table for `/preise` (BIZ-3).
 */
export async function GET(request: Request) {
  const limited = throttle(request, "read", { route: "/api/billing/status", action: "billing.read" });
  if (limited) return limited;
  await connection();
  try {
    return noStore({ ok: true, billing: billingStatus(accountId(request)) });
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
}
