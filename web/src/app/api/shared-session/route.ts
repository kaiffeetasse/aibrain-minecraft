import { connection } from "next/server";

import { guardRead } from "@/lib/guard";
import { clientIp } from "@/lib/ratelimit";
import { sharedSession, touchViewer } from "@/lib/shared-session";

/**
 * Die eine Session: Kennung, Beginn, Server, Konto — und wie viele Leute gerade
 * zusehen. Jeder Aufruf zählt als Präsenz, damit die Seite ehrlich anzeigen
 * kann, dass mehrere Personen dieselbe Session bedienen.
 */
export async function GET(request: Request) {
  const denied = guardRead(request, "/api/shared-session", "session.read");
  if (denied) return denied;
  await connection();

  const viewers = touchViewer(clientIp(request));
  const session = sharedSession();

  return Response.json(
    {
      ok: true,
      viewers,
      session: {
        id: session.id,
        short: session.id.slice(0, 8),
        startedAt: session.startedAt,
        lastSeen: session.lastSeen,
        server: session.server,
        account: session.account,
        note: session.note ?? null,
      },
    },
    { headers: { "cache-control": "no-store" } },
  );
}
