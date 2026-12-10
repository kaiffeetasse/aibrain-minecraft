import { createHmac, timingSafeEqual } from "node:crypto";
import {
  closeSync,
  mkdirSync,
  openSync,
  readFileSync,
  renameSync,
  statSync,
  unlinkSync,
  writeFileSync,
} from "node:fs";
import path from "node:path";

import { appendAudit, dataDir } from "./audit";
import { getAccount, updateAccount } from "./accounts";
import type { Tier } from "./tiers";

/**
 * Billing (BIZ-3). Two pieces, deliberately separable:
 *
 * 1. `PRODUCTS` + `checkoutParams()` — the only place a price exists. The
 *    browser sends a product id, never an amount (AC5). Changing 4,99 € in the
 *    UI is impossible; the server reads this table.
 * 2. `handleEvent()` — one entitlement path for every provider event,
 *    signature-checked and idempotent by event id (AC2). The same function
 *    serves Stripe live and the local test purchase (`AIBRAIN_BILLING_MODE=test`),
 *    so the test exercises the real code, not a stub.
 *
 * State lives in `AIBRAIN_DATA_DIR/billing.json` (seen event ids, open
 * subscriptions) while tier/credits stay in the account store, so quota code
 * is unchanged. A cancel-at-period-end leaves the tier until `cancelAt` and
 * `reconcile()` drops it to free afterwards (AC3).
 */

export type ProductId = "pack50" | "specialist" | "allrounder" | "operator";

export type Product = {
  id: ProductId;
  label: string;
  tier: Tier;
  /** Gross price in euro cents, from docs/MONETIZATION.md §2. */
  priceCents: number;
  currency: "eur";
  interval: "once" | "month";
  credits: number | null;
  creditMonths: number;
  roleBound: boolean;
  summary: string;
};

export const PRODUCTS: Record<ProductId, Product> = {
  pack50: {
    id: "pack50",
    label: "Task-Paket 50",
    tier: "pack50",
    priceCents: 499,
    currency: "eur",
    interval: "once",
    credits: 50,
    creditMonths: 12,
    roleBound: false,
    summary: "50 Aufgaben als Guthaben, 12 Monate gültig, alle Fähigkeiten.",
  },
  specialist: {
    id: "specialist",
    label: "Spezialist",
    tier: "specialist",
    priceCents: 399,
    currency: "eur",
    interval: "month",
    credits: null,
    creditMonths: 0,
    roleBound: true,
    summary: "Ein Beruf (z. B. Holzfäller), unbegrenzte Aufgaben der Rolle, 1 Server.",
  },
  allrounder: {
    id: "allrounder",
    label: "Allrounder",
    tier: "allrounder",
    priceCents: 999,
    currency: "eur",
    interval: "month",
    credits: null,
    creditMonths: 0,
    roleBound: false,
    summary: "Alle Fähigkeiten, 3 Bots, Priorität, Gedächtnis, 300 Aufgaben im Monat.",
  },
  operator: {
    id: "operator",
    label: "Server-Betreiber",
    tier: "operator",
    priceCents: 2499,
    currency: "eur",
    interval: "month",
    credits: null,
    creditMonths: 0,
    roleBound: false,
    summary: "Bis 10 Bots auf einem Server, Rollen frei kombinierbar, Admin-Log.",
  },
};

export function isProductId(value: string): value is ProductId {
  return Object.prototype.hasOwnProperty.call(PRODUCTS, value);
}

export function productList(): Product[] {
  return [PRODUCTS.pack50, PRODUCTS.specialist, PRODUCTS.allrounder, PRODUCTS.operator];
}

export function priceLabel(product: Product): string {
  const euros = (product.priceCents / 100).toFixed(2).replace(".", ",");
  return product.interval === "month" ? `${euros} €/Monat` : `${euros} €`;
}

// ---------------------------------------------------------------- mode

export type BillingMode = "off" | "test" | "live";

/** `test` spends no money and must never be enabled on the public console. */
export function billingMode(): BillingMode {
  const explicit = (process.env.AIBRAIN_BILLING_MODE ?? "").trim().toLowerCase();
  if (explicit === "test") return "test";
  if ((process.env.STRIPE_SECRET_KEY ?? "").trim()) return "live";
  return "off";
}

export function webhookSecret(): string {
  const configured = (process.env.STRIPE_WEBHOOK_SECRET ?? "").trim();
  if (configured) return configured;
  return billingMode() === "test" ? "whsec_test_local" : "";
}

export function publicBaseUrl(request: Request): string {
  const configured = (process.env.AIBRAIN_PUBLIC_URL ?? "").trim();
  if (configured) return configured.replace(/\/$/, "");
  return new URL(request.url).origin;
}

// ---------------------------------------------------------------- signature

export const SIGNATURE_TOLERANCE_S = 300;

export function signPayload(payload: string, timestampSeconds: number, secret: string): string {
  return createHmac("sha256", secret).update(`${timestampSeconds}.${payload}`, "utf8").digest("hex");
}

export type SignatureVerdict =
  | { ok: true; timestamp: number }
  | { ok: false; reason: "no_secret" | "malformed" | "stale" | "bad_signature" };

/** Stripe scheme: `t=<unix>,v1=<hex>[,v1=<hex>]` over `"<t>.<body>"`. */
export function verifySignature(
  rawBody: string,
  header: string | null,
  secret: string,
  nowMs = Date.now(),
): SignatureVerdict {
  if (!secret) return { ok: false, reason: "no_secret" };
  if (!header) return { ok: false, reason: "malformed" };
  let timestamp: number | null = null;
  const signatures: string[] = [];
  for (const part of header.split(",")) {
    const [key, value] = part.split("=", 2).map((piece) => piece?.trim());
    if (key === "t" && value && /^\d+$/.test(value)) timestamp = Number(value);
    if (key === "v1" && value && /^[0-9a-f]{64}$/i.test(value)) signatures.push(value.toLowerCase());
  }
  if (timestamp === null || signatures.length === 0) return { ok: false, reason: "malformed" };
  if (Math.abs(nowMs / 1000 - timestamp) > SIGNATURE_TOLERANCE_S) return { ok: false, reason: "stale" };
  const expected = Buffer.from(signPayload(rawBody, timestamp, secret), "hex");
  for (const candidate of signatures) {
    const given = Buffer.from(candidate, "hex");
    if (given.length === expected.length && timingSafeEqual(given, expected)) return { ok: true, timestamp };
  }
  return { ok: false, reason: "bad_signature" };
}

// ---------------------------------------------------------------- store

type Subscription = {
  product: ProductId;
  subscriptionId: string;
  customerId: string;
  currentPeriodEnd: string | null;
  /** Set when the user cancelled: tier stays until this instant, then free. */
  cancelAt: string | null;
  status: string;
};

type Purchase = {
  at: string;
  accountId: string;
  product: ProductId;
  amountCents: number;
  currency: string;
  eventId: string;
  test: boolean;
};

type Store = {
  schema: "aibrain.billing/1";
  seen: Record<string, { at: string; type: string }>;
  subs: Record<string, Subscription>;
  purchases: Purchase[];
};

const LOCK_STALE_MS = 3_000;
const LOCK_WAIT_MS = 1_000;

export function billingFile(): string {
  return path.join(dataDir(), "billing.json");
}

function emptyStore(): Store {
  return { schema: "aibrain.billing/1", seen: {}, subs: {}, purchases: [] };
}

function readStore(): Store {
  try {
    const parsed = JSON.parse(readFileSync(billingFile(), "utf8")) as Store;
    if (!parsed.seen || !parsed.subs || !Array.isArray(parsed.purchases)) throw new Error("billing.json is incomplete");
    return parsed;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") {
      const store = emptyStore();
      writeStore(store);
      return store;
    }
    throw error;
  }
}

function writeStore(store: Store): void {
  mkdirSync(dataDir(), { recursive: true });
  const target = billingFile();
  const tmp = `${target}.${process.pid}.${Date.now()}.tmp`;
  writeFileSync(tmp, `${JSON.stringify(store, null, 2)}\n`, { mode: 0o600 });
  renameSync(tmp, target);
}

function sleepSync(ms: number): void {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function withStoreLock<T>(fn: () => T): T {
  mkdirSync(dataDir(), { recursive: true });
  const lock = path.join(dataDir(), "billing.lock");
  const deadline = Date.now() + LOCK_WAIT_MS;
  for (;;) {
    try {
      const fd = openSync(lock, "wx");
      try {
        return fn();
      } finally {
        closeSync(fd);
        try {
          unlinkSync(lock);
        } catch {
          /* already gone */
        }
      }
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
      try {
        if (Date.now() - statSync(lock).mtimeMs > LOCK_STALE_MS) {
          unlinkSync(lock);
          continue;
        }
      } catch {
        continue;
      }
      if (Date.now() > deadline) throw new Error("billing store is locked (stale lock?)");
      sleepSync(10);
    }
  }
}

// ---------------------------------------------------------------- events

type StripeObject = Record<string, unknown> & { id?: string; metadata?: Record<string, string> };

export type BillingEvent = {
  id: string;
  type: string;
  created?: number;
  data: { object: StripeObject };
};

export type EventResult = {
  status: "applied" | "duplicate" | "ignored";
  detail: string;
  accountId?: string;
};

function str(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

function isoFromUnix(value: unknown): string | null {
  const seconds = typeof value === "number" ? value : Number(str(value) ?? "");
  if (!Number.isFinite(seconds) || seconds <= 0) return null;
  return new Date(seconds * 1000).toISOString();
}

/**
 * Apply one provider event exactly once. Unknown types are acknowledged
 * (`ignored`) so Stripe does not retry forever; a duplicate id changes nothing.
 */
export function handleEvent(event: BillingEvent, now = new Date(), test = false): EventResult {
  const type = String(event.type || "");
  const eventId = String(event.id || "");
  if (!eventId) return { status: "ignored", detail: "event without id" };

  return withStoreLock(() => {
    const store = readStore();
    if (store.seen[eventId]) {
      return { status: "duplicate" as const, detail: `event ${eventId} was already applied` };
    }
    const object = event.data?.object ?? {};
    const metadata = (object.metadata ?? {}) as Record<string, string>;
    let result: EventResult;

    switch (type) {
      case "checkout.session.completed": {
        result = applyCheckout(store, object, metadata, eventId, now, test);
        break;
      }
      case "customer.subscription.updated": {
        result = applySubscriptionUpdate(store, object, metadata);
        break;
      }
      case "customer.subscription.deleted": {
        result = applySubscriptionDeleted(store, object, metadata, now);
        break;
      }
      case "invoice.payment_failed": {
        const accountId = str(metadata.accountId) ?? str(object.client_reference_id);
        if (accountId && store.subs[accountId]) {
          store.subs[accountId] = { ...store.subs[accountId], status: "past_due" };
          result = { status: "applied", detail: "payment failed, tier kept until retry limit", accountId };
        } else {
          result = { status: "ignored", detail: "payment failed for an unknown subscription" };
        }
        break;
      }
      default:
        result = { status: "ignored", detail: `unhandled type ${type || "(none)"}` };
    }

    if (result.status !== "ignored" || result.detail.startsWith("unknown")) {
      store.seen[eventId] = { at: now.toISOString(), type };
      writeStore(store);
    }
    if (result.accountId) {
      appendAudit({
        at: now.toISOString(),
        actor: "billing",
        action: `billing.${type || "event"}`,
        account: result.accountId,
        outcome: result.status,
        detail: result.detail,
        event: eventId,
      });
    }
    return result;
  });
}

function applyCheckout(
  store: Store,
  object: StripeObject,
  metadata: Record<string, string>,
  eventId: string,
  now: Date,
  test: boolean,
): EventResult {
  const accountId = str(object.client_reference_id) ?? str(metadata.accountId);
  const productId = str(metadata.product) ?? "";
  if (!accountId) return { status: "ignored", detail: "checkout without account id" };
  if (!isProductId(productId)) return { status: "ignored", detail: `unknown product ${productId || "(none)"}`, accountId };
  const product = PRODUCTS[productId];
  const account = getAccount(accountId, now);

  if (product.credits !== null) {
    const stacked = (account.credits ?? 0) + product.credits;
    const expire = new Date(now);
    expire.setUTCMonth(expire.getUTCMonth() + product.creditMonths);
    const keepTier = account.tier !== "free" && account.tier !== "pack50";
    updateAccount(
      accountId,
      {
        ...(keepTier ? {} : { tier: "pack50" as Tier }),
        credits: stacked,
        creditsExpireAt: expire.toISOString(),
      },
      "billing",
      now,
    );
  } else {
    const role = product.roleBound ? str(metadata.roleNames) ?? str(metadata.role) : null;
    updateAccount(accountId, { tier: product.tier, role: product.roleBound ? role : null }, "billing", now);
    const subscriptionId = str(object.subscription) ?? str(object.id) ?? `sub-${eventId}`;
    store.subs[accountId] = {
      product: productId,
      subscriptionId,
      customerId: str(object.customer) ?? "",
      currentPeriodEnd: isoFromUnix(object.expires_at) ?? null,
      cancelAt: null,
      status: "active",
    };
  }

  store.purchases.push({
    at: now.toISOString(),
    accountId,
    product: productId,
    amountCents: typeof object.amount_total === "number" ? object.amount_total : product.priceCents,
    currency: str(object.currency) ?? product.currency,
    eventId,
    test,
  });
  return {
    status: "applied",
    detail: `${product.label} credited (${priceLabel(product)})`,
    accountId,
  };
}

function applySubscriptionUpdate(
  store: Store,
  object: StripeObject,
  metadata: Record<string, string>,
): EventResult {
  const accountId = str(metadata.accountId);
  const subscriptionId = str(object.id) ?? "";
  const account = accountId ?? Object.keys(store.subs).find((key) => store.subs[key].subscriptionId === subscriptionId) ?? null;
  if (!account) return { status: "ignored", detail: "subscription update for an unknown account" };
  const existing = store.subs[account];
  if (!existing) return { status: "ignored", detail: "subscription update without a local subscription", accountId: account };

  const periodEnd = isoFromUnix(object.current_period_end) ?? existing.currentPeriodEnd;
  const cancel = object.cancel_at_period_end === true || str(object.cancel_at) !== null;
  store.subs[account] = {
    ...existing,
    subscriptionId: subscriptionId || existing.subscriptionId,
    currentPeriodEnd: periodEnd,
    cancelAt: cancel ? (isoFromUnix(object.cancel_at) ?? periodEnd) : null,
    status: str(object.status) ?? existing.status,
  };
  return {
    status: "applied",
    detail: cancel ? `cancelled, tier stays until ${store.subs[account].cancelAt ?? "period end"}` : "subscription updated",
    accountId: account,
  };
}

function applySubscriptionDeleted(
  store: Store,
  object: StripeObject,
  metadata: Record<string, string>,
  now: Date,
): EventResult {
  const subscriptionId = str(object.id) ?? "";
  const accountId =
    str(metadata.accountId) ??
    Object.keys(store.subs).find((key) => store.subs[key].subscriptionId === subscriptionId) ??
    null;
  if (!accountId) return { status: "ignored", detail: "deleted subscription without account" };
  delete store.subs[accountId];
  updateAccount(accountId, { tier: "free", role: null }, "billing", now);
  return { status: "applied", detail: "subscription ended, account back on free", accountId };
}

// ---------------------------------------------------------------- reconcile

/**
 * Lazy downgrade for a cancellation that took effect. Called before a task
 * starts and whenever the billing status is read, so a lapsed subscription
 * never keeps an unlimited tier (AC3).
 */
export function reconcile(accountId: string, now = new Date()): { downgraded: boolean; tier: Tier } {
  const store = readStore();
  const sub = store.subs[accountId];
  if (!sub?.cancelAt) return { downgraded: false, tier: getAccount(accountId, now).tier };
  if (Date.parse(sub.cancelAt) > now.getTime()) return { downgraded: false, tier: getAccount(accountId, now).tier };

  const updated = withStoreLock(() => {
    const fresh = readStore();
    delete fresh.subs[accountId];
    writeStore(fresh);
    return updateAccount(accountId, { tier: "free", role: null }, "billing", now);
  });
  appendAudit({
    at: now.toISOString(),
    actor: "billing",
    action: "billing.subscription_ended",
    account: accountId,
    outcome: "applied",
    detail: `cancellation due ${sub.cancelAt}, account back on free`,
  });
  return { downgraded: true, tier: updated.tier };
}

export type BillingStatus = {
  mode: BillingMode;
  tier: Tier;
  role: string | null;
  subscription: Subscription | null;
  purchases: Pick<Purchase, "at" | "product" | "amountCents" | "currency">[];
  products: { id: ProductId; label: string; price: string; summary: string; tier: Tier }[];
};

/**
 * The price table as the shop needs it — no account data, so it is safe to
 * hand to an anonymous visitor on `/preise` (WEB-8: a product page that shows
 * no products until someone types an access code is broken).
 */
export function productCatalog(): { id: ProductId; label: string; price: string; summary: string; tier: Tier }[] {
  return productList().map((product) => ({
    id: product.id,
    label: product.label,
    price: priceLabel(product),
    summary: product.summary,
    tier: product.tier,
  }));
}

export function billingStatus(accountId: string, now = new Date()): BillingStatus {
  reconcile(accountId, now);
  const account = getAccount(accountId, now);
  const store = readStore();
  return {
    mode: billingMode(),
    tier: account.tier,
    role: account.role,
    subscription: store.subs[accountId] ?? null,
    purchases: store.purchases
      .filter((purchase) => purchase.accountId === accountId)
      .slice(-5)
      .map(({ at, product, amountCents, currency }) => ({ at, product, amountCents, currency })),
    products: productCatalog(),
  };
}

// ---------------------------------------------------------------- checkout

export type CheckoutInput = {
  productId: ProductId;
  accountId: string;
  origin: string;
  role?: string | null;
};

/** Stripe form params. The price comes from PRODUCTS, never from the request. */
export function checkoutParams(input: CheckoutInput): Record<string, string> {
  const product = PRODUCTS[input.productId];
  const params: Record<string, string> = {
    mode: product.interval === "month" ? "subscription" : "payment",
    success_url: `${input.origin}/preise?erfolg=1`,
    cancel_url: `${input.origin}/preise?abgebrochen=1`,
    client_reference_id: input.accountId,
    "metadata[accountId]": input.accountId,
    "metadata[product]": product.id,
    "line_items[0][quantity]": "1",
    "line_items[0][price_data][currency]": product.currency,
    "line_items[0][price_data][unit_amount]": String(product.priceCents),
    "line_items[0][price_data][product_data][name]": `Blockmate ${product.label}`,
  };
  if (product.credits !== null) {
    params["line_items[0][price_data][product_data][description]"] = product.summary;
  } else {
    params["line_items[0][price_data][recurring][interval]"] = "month";
  }
  if (product.roleBound && input.role) params["metadata[role]"] = input.role;
  return params;
}

export type CheckoutResult = { ok: true; url: string; mode: BillingMode } | { ok: false; error: string; detail: string };

/**
 * Ask Stripe for a hosted Checkout session. Without a key nothing is charged
 * and nothing is promised: `off` answers with a plain-language error (and the
 * UI shows a note instead of a dead button). In `test` mode the URL is a local
 * purchase that runs through the same signed webhook path.
 */
export async function createCheckout(input: CheckoutInput, fetchImpl: typeof fetch = fetch): Promise<CheckoutResult> {
  const mode = billingMode();
  if (mode === "off") {
    return {
      ok: false,
      error: "billing_unconfigured",
      detail: "Bezahlung ist auf diesem Server noch nicht eingerichtet (STRIPE_SECRET_KEY fehlt).",
    };
  }
  if (mode === "test") {
    const query = new URLSearchParams({ product: input.productId, account: input.accountId });
    if (input.role) query.set("role", input.role);
    return { ok: true, url: `/api/billing/test-purchase?${query.toString()}`, mode };
  }

  const body = new URLSearchParams(checkoutParams(input));
  const response = await fetchImpl("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST",
    headers: {
      authorization: `Bearer ${(process.env.STRIPE_SECRET_KEY ?? "").trim()}`,
      "content-type": "application/x-www-form-urlencoded",
    },
    body: body.toString(),
    cache: "no-store",
  });
  const payload = (await response.json().catch(() => ({}))) as { url?: string; error?: { message?: string } };
  if (!response.ok || !payload.url) {
    return {
      ok: false,
      error: "checkout_failed",
      detail: payload.error?.message ?? `Stripe antwortete mit HTTP ${response.status}.`,
    };
  }
  return { ok: true, url: payload.url, mode };
}
