import { redirect } from "next/navigation";
import { connection } from "next/server";

import { type BillingEvent, PRODUCTS, billingMode, handleEvent, isProductId, signPayload, verifySignature, webhookSecret } from "@/lib/billing";
import { guardRead } from "@/lib/guard";

/**
 * Local test purchase (BIZ-3 test mode only). It builds the same event Stripe
 * would send, signs it with the webhook secret and pushes the raw body through
 * `verifySignature` + `handleEvent` — so the proof covers signature checking
 * and idempotency, not a shortcut around them. Live mode answers 404.
 */
export async function GET(request: Request) {
  // Request-scoped: never prerender (cacheComponents forbids `dynamic` here).
  await connection();
  if (billingMode() !== "test") return new Response("not found", { status: 404 });
  const denied = guardRead(request, "/api/billing/test-purchase", "billing.test_purchase");
  if (denied) return denied;

  const url = new URL(request.url);
  const product = (url.searchParams.get("product") ?? "").trim();
  const account = (url.searchParams.get("account") ?? "local").trim() || "local";
  const role = (url.searchParams.get("role") ?? "").trim();
  if (!isProductId(product)) redirect("/preise?fehler=unknown_product");

  const price = PRODUCTS[product];
  const event: BillingEvent = {
    id: `evt_test_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`,
    type: "checkout.session.completed",
    created: Math.floor(Date.now() / 1000),
    data: {
      object: {
        id: `cs_test_${Math.random().toString(36).slice(2, 10)}`,
        amount_total: price.priceCents,
        currency: price.currency,
        client_reference_id: account,
        customer: `cus_test_${account}`,
        subscription: price.interval === "month" ? `sub_test_${Date.now().toString(36)}` : undefined,
        metadata: { accountId: account, product, ...(role ? { role } : {}) },
      },
    },
  };

  const raw = JSON.stringify(event);
  const timestamp = Math.floor(Date.now() / 1000);
  const signature = signPayload(raw, timestamp, webhookSecret());
  const verdict = verifySignature(raw, `t=${timestamp},v1=${signature}`, webhookSecret());
  if (!verdict.ok) redirect("/preise?fehler=signatur");

  const result = handleEvent(event);
  const status = result.status === "applied" ? "erfolg" : result.status === "duplicate" ? "schon-gebucht" : "fehler";
  redirect(`/preise?${status}=1&produkt=${product}`);
}
