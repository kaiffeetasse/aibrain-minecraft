import { type BillingEvent, handleEvent, verifySignature, webhookSecret } from "@/lib/billing";
import { throttle } from "@/lib/guard";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * Provider webhook (BIZ-3 AC1/AC2). No console token: Stripe cannot send one.
 * The HMAC signature over the raw body is the authentication, and the event id
 * makes a replay a no-op. Raw text is read before any JSON parsing so the
 * signature is checked against exactly what was sent.
 */
export async function POST(request: Request) {
  const limited = throttle(request, "read", { route: "/api/billing/webhook", action: "billing.webhook" });
  if (limited) return limited;

  const raw = await request.text();
  const verdict = verifySignature(raw, request.headers.get("stripe-signature"), webhookSecret());
  if (!verdict.ok) {
    return noStore(
      {
        ok: false,
        error: `signature_${verdict.reason}`,
        detail:
          verdict.reason === "no_secret"
            ? "Webhook-Secret ist nicht gesetzt (STRIPE_WEBHOOK_SECRET)."
            : "Signatur ungültig — Ereignis nicht angewendet.",
      },
      verdict.reason === "no_secret" ? 503 : 400,
    );
  }

  let event: BillingEvent;
  try {
    event = JSON.parse(raw) as BillingEvent;
  } catch {
    return noStore({ ok: false, error: "invalid_json" }, 400);
  }
  if (!event?.id || !event?.type || !event?.data?.object) {
    return noStore({ ok: false, error: "invalid_event", detail: "id, type und data.object fehlen." }, 400);
  }

  try {
    const result = handleEvent(event);
    return noStore({ ok: true, ...result, received: true });
  } catch (error) {
    // 500 so the provider retries; the event id makes the retry safe.
    return noStore({ ok: false, error: "apply_failed", detail: error instanceof Error ? error.message : String(error) }, 500);
  }
}
