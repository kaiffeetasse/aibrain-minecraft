import { connection } from "next/server";

import { billingMode, createCheckout, isProductId, publicBaseUrl } from "@/lib/billing";
import { guard } from "@/lib/guard";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function accountId(request: Request): string {
  return (request.headers.get("x-aibrain-account") ?? "local").trim() || "local";
}

/**
 * Start a purchase (BIZ-3 AC5). The body carries a product id only; the amount
 * is looked up server-side in `PRODUCTS`, so a manipulated client cannot buy a
 * 24,99 € plan for one cent.
 */
export async function POST(request: Request) {
  const denied = guard(request, "command", { route: "/api/billing/checkout", action: "billing.checkout", audit: true });
  if (denied) return denied;
  await connection();

  const body = (await request.json().catch(() => null)) as { product?: string; role?: string | null } | null;
  const product = typeof body?.product === "string" ? body.product.trim() : "";
  if (!isProductId(product)) return noStore({ ok: false, error: "unknown_product", detail: product || "(leer)" }, 400);

  const result = await createCheckout({
    productId: product,
    accountId: accountId(request),
    origin: publicBaseUrl(request),
    role: typeof body?.role === "string" ? body.role : null,
  });
  if (!result.ok) {
    return noStore({ ok: false, error: result.error, detail: result.detail }, result.error === "billing_unconfigured" ? 503 : 502);
  }
  return noStore({ ok: true, url: result.url, mode: result.mode });
}

/** The UI shows "noch nicht eingerichtet" instead of a dead buy button. */
export async function GET(request: Request) {
  const denied = guard(request, "read", { route: "/api/billing/checkout", action: "billing.mode" }, "viewer");
  if (denied) return denied;
  return noStore({ ok: true, mode: billingMode() });
}
