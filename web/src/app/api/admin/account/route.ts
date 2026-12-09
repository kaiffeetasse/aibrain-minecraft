import { connection } from "next/server";

import { auditFile, getAccount, updateAccount } from "@/lib/accounts";
import { guard, guardRead } from "@/lib/guard";
import { quotaState } from "@/lib/quota";
import { TIERS, isTier } from "@/lib/tiers";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * Support/admin view of one entitlement (BIZ-1 AC6). Same control token as
 * the rest of the console; every change lands in data/audit.jsonl.
 */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/admin/account", "admin.account.read");
  if (denied) return denied;
  await connection();
  const id = new URL(request.url).searchParams.get("id") ?? "local";
  try {
    const account = getAccount(id);
    return noStore({ ok: true, account, quota: quotaState(account), tiers: TIERS, audit: auditFile() });
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
}

type Body = {
  id?: string;
  tier?: string;
  role?: string | null;
  credits?: number | null;
  creditsExpireAt?: string | null;
  used?: number;
  whitelist?: string[];
  actor?: string;
};

export async function POST(request: Request) {
  const denied = guard(request, "command", { route: "/api/admin/account", action: "admin.account.update", audit: true });
  if (denied) return denied;

  const body = (await request.json().catch(() => null)) as Body | null;
  if (!body) return noStore({ ok: false, error: "invalid_json" }, 400);
  const id = (body.id ?? "local").trim() || "local";
  const patch: Parameters<typeof updateAccount>[1] = {};

  if (body.tier !== undefined) {
    if (!isTier(body.tier)) return noStore({ ok: false, error: "unknown_tier", detail: body.tier }, 400);
    patch.tier = body.tier;
  }
  if (body.role !== undefined) {
    if (body.role !== null && !/^[a-z_]{3,24}$/.test(body.role)) {
      return noStore({ ok: false, error: "invalid_role" }, 400);
    }
    patch.role = body.role;
  }
  if (body.credits !== undefined) {
    if (body.credits !== null && (!Number.isInteger(body.credits) || body.credits < 0 || body.credits > 100_000)) {
      return noStore({ ok: false, error: "invalid_credits" }, 400);
    }
    patch.credits = body.credits;
  }
  if (body.creditsExpireAt !== undefined) {
    if (body.creditsExpireAt !== null && Number.isNaN(Date.parse(body.creditsExpireAt))) {
      return noStore({ ok: false, error: "invalid_credits_expiry" }, 400);
    }
    patch.creditsExpireAt = body.creditsExpireAt;
  }
  if (body.used !== undefined) {
    if (!Number.isInteger(body.used) || body.used < 0 || body.used > 1_000_000) {
      return noStore({ ok: false, error: "invalid_used" }, 400);
    }
    patch.used = body.used;
  }
  if (body.whitelist !== undefined) {
    if (
      !Array.isArray(body.whitelist) ||
      body.whitelist.length > 50 ||
      body.whitelist.some((host) => typeof host !== "string" || host.length < 1 || host.length > 253)
    ) {
      return noStore({ ok: false, error: "invalid_whitelist" }, 400);
    }
    patch.whitelist = body.whitelist;
  }
  if (Object.keys(patch).length === 0) return noStore({ ok: false, error: "nothing_to_update" }, 400);

  try {
    const account = updateAccount(id, patch, (body.actor ?? "admin").slice(0, 40));
    return noStore({ ok: true, account, quota: quotaState(account), audit: auditFile() });
  } catch (error) {
    return noStore({ ok: false, error: "update_failed", detail: error instanceof Error ? error.message : String(error) }, 400);
  }
}
