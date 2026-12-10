import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { getAccount } from "../accounts";
import {
  PRODUCTS,
  billingFile,
  billingStatus,
  checkoutParams,
  handleEvent,
  reconcile,
  signPayload,
  verifySignature,
  type BillingEvent,
} from "../billing";
import { POST as webhook } from "../../app/api/billing/webhook/route";

let dir: string;
const ENV = { ...process.env };
const SECRET = "whsec_unit_test";

beforeEach(() => {
  dir = mkdtempSync(path.join(tmpdir(), "aibrain-billing-"));
  process.env.AIBRAIN_DATA_DIR = path.join(dir, "data");
  process.env.STRIPE_WEBHOOK_SECRET = SECRET;
  process.env.AIBRAIN_BILLING_MODE = "test";
  delete process.env.STRIPE_SECRET_KEY;
  delete process.env.AIBRAIN_QUOTA_DISABLED;
});

afterEach(() => {
  process.env = { ...ENV };
  rmSync(dir, { recursive: true, force: true });
});

const T0 = new Date("2026-12-09T10:00:00Z");

function checkoutEvent(overrides: Partial<Record<string, unknown>> = {}, id = "evt_1"): BillingEvent {
  return {
    id,
    type: "checkout.session.completed",
    created: Math.floor(T0.getTime() / 1000),
    data: {
      object: {
        id: "cs_1",
        amount_total: 499,
        currency: "eur",
        client_reference_id: "local",
        customer: "cus_1",
        subscription: "sub_1",
        metadata: { accountId: "local", product: "pack50" },
        ...overrides,
      },
    },
  };
}

function signatureHeader(raw: string, timestamp = Math.floor(Date.now() / 1000)) {
  return `t=${timestamp},v1=${signPayload(raw, timestamp, SECRET)}`;
}

describe("Stripe signature (BIZ-3)", () => {
  it("accepts a fresh signature and rejects a tampered body", () => {
    const raw = JSON.stringify({ id: "evt_1" });
    const now = Date.now();
    expect(verifySignature(raw, signatureHeader(raw), SECRET, now).ok).toBe(true);
    expect(verifySignature(`${raw} `, signatureHeader(raw), SECRET, now)).toEqual({ ok: false, reason: "bad_signature" });
  });

  it("rejects a stale timestamp and a missing secret", () => {
    const raw = "{}";
    const old = Math.floor(Date.now() / 1000) - 3600;
    expect(verifySignature(raw, signatureHeader(raw, old), SECRET)).toEqual({ ok: false, reason: "stale" });
    expect(verifySignature(raw, signatureHeader(raw), "")).toEqual({ ok: false, reason: "no_secret" });
    expect(verifySignature(raw, "garbage", SECRET)).toEqual({ ok: false, reason: "malformed" });
  });
});

describe("price table (AC5)", () => {
  it("takes the amount from PRODUCTS, not from the request", () => {
    const params = checkoutParams({ productId: "pack50", accountId: "local", origin: "https://example.org" });
    expect(params["line_items[0][price_data][unit_amount]"]).toBe("499");
    expect(params.mode).toBe("payment");
    expect(params["metadata[product]"]).toBe("pack50");
    expect(params["metadata[accountId]"]).toBe("local");
    expect(params["line_items[0][price_data][unit_amount]"]).toBe(String(PRODUCTS.pack50.priceCents));
    expect(PRODUCTS.operator.priceCents).toBe(2499);
    expect(
      checkoutParams({ productId: "allrounder", accountId: "local", origin: "x" })["line_items[0][price_data][recurring][interval]"],
    ).toBe("month");
  });
});

describe("entitlements (AC1/AC2/AC3)", () => {
  it("credits 50 tasks for the task pack and stores a 12-month expiry", () => {
    const result = handleEvent(checkoutEvent(), T0);
    expect(result.status).toBe("applied");
    const account = getAccount("local", T0);
    expect(account.tier).toBe("pack50");
    expect(account.credits).toBe(50);
    expect(account.creditsExpireAt).toBe("2027-12-09T10:00:00.000Z");
    const store = JSON.parse(readFileSync(billingFile(), "utf8"));
    expect(store.purchases).toHaveLength(1);
    expect(store.seen.evt_1).toBeDefined();
  });

  it("applies a replayed event id only once (AC2)", () => {
    expect(handleEvent(checkoutEvent(), T0).status).toBe("applied");
    expect(handleEvent(checkoutEvent(), T0).status).toBe("duplicate");
    expect(getAccount("local", T0).credits).toBe(50);
    const store = JSON.parse(readFileSync(billingFile(), "utf8"));
    expect(store.purchases).toHaveLength(1);
  });

  it("ignores unknown products and keeps the account free", () => {
    const event = checkoutEvent({ metadata: { accountId: "local", product: "free-lunch" } }, "evt_x");
    expect(handleEvent(event, T0).status).toBe("ignored");
    const account = getAccount("local", T0);
    expect(account.tier).toBe("free");
    expect(account.credits).toBeNull();
  });

  it("keeps a cancelled subscription until the period end, then drops to free (AC3)", () => {
    handleEvent(
      checkoutEvent({ metadata: { accountId: "local", product: "specialist", role: "lumberjack" } }, "evt_sub"),
      T0,
    );
    let account = getAccount("local", T0);
    expect(account.tier).toBe("specialist");
    expect(account.role).toBe("lumberjack");

    const periodEnd = Math.floor(new Date("2027-01-09T10:00:00Z").getTime() / 1000);
    handleEvent(
      {
        id: "evt_cancel",
        type: "customer.subscription.updated",
        data: { object: { id: "sub_1", customer: "cus_1", metadata: { accountId: "local" }, current_period_end: periodEnd, cancel_at_period_end: true, status: "active" } },
      },
      T0,
    );
    expect(billingStatus("local", new Date("2027-01-01T00:00:00Z")).tier).toBe("specialist");
    expect(reconcile("local", new Date("2027-01-01T00:00:00Z")).downgraded).toBe(false);

    const afterEnd = new Date("2027-01-10T00:00:00Z");
    expect(reconcile("local", afterEnd).downgraded).toBe(true);
    account = getAccount("local", afterEnd);
    expect(account.tier).toBe("free");
    expect(account.role).toBeNull();
  });

  it("ends the subscription immediately on customer.subscription.deleted", () => {
    handleEvent(checkoutEvent({ metadata: { accountId: "local", product: "allrounder" } }, "evt_sub2"), T0);
    expect(getAccount("local", T0).tier).toBe("allrounder");
    handleEvent(
      { id: "evt_del", type: "customer.subscription.deleted", data: { object: { id: "sub_1", metadata: { accountId: "local" } } } },
      T0,
    );
    expect(getAccount("local", T0).tier).toBe("free");
  });
});

describe("webhook route (AC1/AC2 end to end)", () => {
  it("verifies the signature, applies once and answers a replay with duplicate", async () => {
    const raw = JSON.stringify(checkoutEvent({}, "evt_route"));
    const call = () =>
      webhook(
        new Request("http://127.0.0.1:3101/api/billing/webhook", {
          method: "POST",
          headers: { "stripe-signature": signatureHeader(raw), "content-type": "application/json" },
          body: raw,
        }),
      );

    const first = await call();
    expect(first.status).toBe(200);
    expect((await first.json()).status).toBe("applied");
    expect(getAccount("local").credits).toBe(50);

    const second = await call();
    expect(second.status).toBe(200);
    expect((await second.json()).status).toBe("duplicate");
    expect(getAccount("local").credits).toBe(50);

    const forged = await webhook(
      new Request("http://127.0.0.1:3101/api/billing/webhook", {
        method: "POST",
        headers: { "stripe-signature": `t=${Math.floor(Date.now() / 1000)},v1=${"0".repeat(64)}` },
        body: raw,
      }),
    );
    expect(forged.status).toBe(400);
    expect((await forged.json()).error).toBe("signature_bad_signature");
  });
});

describe("productCatalog (WEB-8: the shop shows prices without a login)", () => {
  it("lists every product with a price and no account data", async () => {
    const { productCatalog } = await import("../billing");
    const catalog = productCatalog();
    expect(catalog.map((entry) => entry.id)).toEqual(["pack50", "specialist", "allrounder", "operator"]);
    for (const entry of catalog) {
      expect(entry.label.length).toBeGreaterThan(0);
      expect(entry.price).toMatch(/€/);
      expect(Object.keys(entry).sort()).toEqual(["id", "label", "price", "summary", "tier"]);
    }
  });
});
