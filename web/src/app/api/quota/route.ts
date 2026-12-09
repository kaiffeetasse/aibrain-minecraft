import { connection } from "next/server";

import { getAccount } from "@/lib/accounts";
import { guardRead } from "@/lib/guard";
import { quotaState } from "@/lib/quota";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

function accountId(request: Request): string {
  return (request.headers.get("x-aibrain-account") ?? "local").trim() || "local";
}

/** Plan badge + watermark data for the console (BIZ-1). */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/quota", "quota");
  if (denied) return denied;
  await connection();
  try {
    return noStore({ ok: true, quota: quotaState(getAccount(accountId(request))) });
  } catch (error) {
    return noStore({ ok: false, error: "unknown_account", detail: error instanceof Error ? error.message : String(error) }, 404);
  }
}
