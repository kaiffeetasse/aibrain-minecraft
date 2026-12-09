import { connection } from "next/server";

import { guard } from "@/lib/guard";
import { parseEntryAddress } from "@/lib/entry";
import { pingServer } from "@/lib/ping";
import { TargetError, validateTarget } from "@/lib/targets";

function noStore(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

/**
 * WEB-8: status ping for the address field. The entry page asks this while the
 * user types the first task — a wrong address is visible in under a second,
 * without starting anything. Only the Minecraft status handshake is sent.
 */
export async function POST(request: Request) {
  const denied = guard(request, "ping", { route: "/api/ping", action: "ping" });
  if (denied) return denied;
  await connection();

  const body = (await request.json().catch(() => null)) as { address?: unknown } | null;
  const address = typeof body?.address === "string" ? body.address : "";
  const parsed = parseEntryAddress(address);
  if (!parsed.ok) return noStore({ ok: false, error: parsed.error }, 400);

  try {
    await validateTarget(parsed.value.host);
  } catch (error) {
    if (error instanceof TargetError) {
      return noStore({ ok: false, error: error.code, detail: error.message }, error.code === "target_not_allowed" ? 403 : 400);
    }
    return noStore({ ok: false, error: "dns_failed" }, 400);
  }

  const status = await pingServer(parsed.value.host, parsed.value.gamePort);
  return noStore({ ok: true, address: parsed.value.address, status });
}
