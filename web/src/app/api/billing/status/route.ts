import { connection } from "next/server";

import { identityProbe } from "@/lib/auth";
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
 *
 * WEB-8: the price table is public — a shop that shows "Preise werden geladen…"
 * forever to a first visitor is not honest. An anonymous caller gets the
 * catalog with `signedIn:false` and no account (tier/role null); buying still
 * needs the access code.
 */
export async function GET(request: Request) {
  const limited = throttle(request, "read", { route: "/api/billing/status", action: "billing.read" });
  if (limited) return limited;
  if (!identityProbe(request).signedIn) {
    return noStore({
      ok: true,
      signedIn: false,
      billing: {
        mode: billingMode(),
        tier: null,
        role: null,
        subscription: null,
        purchases: [],
        products: productCatalog(),
      },
    });
  }
  await connection();
  try {
    return noStore({ ok: true, signedIn: true, billing: billingStatus(accountId(request)) });
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
}
